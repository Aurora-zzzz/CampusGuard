"""Run Qwen2.5 + a CampusGuard compact LoRA adapter on Validation."""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "data/phase2_final_v2/campusguard_final_500_v2.jsonl"
DEFAULT_ADAPTER = ROOT / "runs/qwen25_1.5b_campus_lora"
DEFAULT_OUTPUT = ROOT / "runs/sft_compact/qwen25_1.5b_campus_lora_val.jsonl"
SYSTEM_PROMPT = (
    "你是 CampusGuard 校园社区内容审核模型。"
    "根据正文和上下文判断风险标签及建议处置等级。"
    "只输出一个 JSON 对象，字段必须是 predicted_risk_labels 和 "
    "suggested_disposition。风险标签只能使用 bullying_abuse、"
    "scam_illegal_ad、privacy_exposure、vulgar_harassment；"
    "正常内容的风险标签为空数组，正常内容建议 L4。"
)
LABELS = {"bullying_abuse", "scam_illegal_ad", "privacy_exposure", "vulgar_harassment"}
DISPOSITIONS = {"L1", "L2", "L3", "L4"}
PROMPT_VERSION = "compact_sft_v1"

os.environ.setdefault("MODELSCOPE_HOME", str(ROOT / ".modelscope"))
os.environ.setdefault("MODELSCOPE_CACHE", str(ROOT / ".modelscope_cache"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def resolve_model(model_path: str) -> str:
    if Path(model_path).exists():
        return model_path
    if model_path.lower().startswith("qwen/"):
        from modelscope import snapshot_download

        return str(snapshot_download(model_path))
    return model_path


def parse_json(content: str) -> dict[str, Any]:
    text = content.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        value = None
        for index, char in enumerate(text):
            if char != "{":
                continue
            try:
                candidate, _ = decoder.raw_decode(text[index:])
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict):
                value = candidate
                break
        if value is None:
            raise ValueError("model output is not valid JSON")
    if not isinstance(value, dict):
        raise ValueError("model output must be a JSON object")
    labels = value.get("predicted_risk_labels")
    disposition = value.get("suggested_disposition")
    if not isinstance(labels, list) or any(item not in LABELS for item in labels):
        raise ValueError("invalid predicted_risk_labels")
    if len(labels) != len(set(labels)):
        raise ValueError("duplicate predicted_risk_labels")
    if disposition not in DISPOSITIONS:
        raise ValueError("invalid suggested_disposition")
    return {"predicted_risk_labels": labels, "suggested_disposition": disposition}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run compact CampusGuard SFT adapter")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--adapter-path", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--model-path", default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--split", choices=["val", "test"], default="val")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    if not torch.cuda.is_available():
        raise RuntimeError("SFT adapter inference requires CUDA")
    if not args.adapter_path.exists():
        raise FileNotFoundError(f"adapter not found: {args.adapter_path}")

    rows = [row for row in read_jsonl(args.input) if row.get("split") == args.split]
    if args.limit is not None:
        rows = rows[: args.limit]
    if not rows:
        raise ValueError("no selected rows")
    model_path = resolve_model(args.model_path)
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    quant_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=dtype,
    )
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    base = AutoModelForCausalLM.from_pretrained(
        model_path,
        quantization_config=quant_config,
        device_map="auto",
        torch_dtype=dtype,
        trust_remote_code=True,
    )
    model = PeftModel.from_pretrained(base, str(args.adapter_path))
    model.eval()

    existing: dict[str, dict[str, Any]] = {}
    if args.output.exists():
        existing = {row["id"]: row for row in read_jsonl(args.output)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    ordered_ids = [row["id"] for row in rows]
    for index, row in enumerate(rows, start=1):
        case_id = row["id"]
        old = existing.get(case_id)
        if old and old.get("status") == "success" and old.get("prompt_version") == PROMPT_VERSION:
            print(f"[{index}/{len(rows)}] {case_id}: skip existing success")
            continue
        context = row.get("context") or "无上下文"
        user = f"正文：{row.get('text', '')}\n上下文：{context}"
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ]
        raw: str | None = None
        try:
            try:
                prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
            except TypeError:
                prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = tokenizer([prompt], return_tensors="pt")
            device = next(model.parameters()).device
            inputs = {key: value.to(device) for key, value in inputs.items()}
            started = time.perf_counter()
            with torch.inference_mode():
                outputs = model.generate(
                    **inputs,
                    max_new_tokens=128,
                    do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                )
            generated = outputs[0][inputs["input_ids"].shape[1] :]
            raw = tokenizer.decode(generated, skip_special_tokens=True).strip()
            prediction = parse_json(raw)
            existing[case_id] = {
                "id": case_id,
                "backend": "qwen_sft_compact",
                "model": args.model_path,
                "adapter_path": str(args.adapter_path),
                "prompt_version": PROMPT_VERSION,
                "split": args.split,
                "status": "success",
                "prediction": prediction,
                "raw_output": raw,
                "error": None,
                "latency_seconds": round(time.perf_counter() - started, 3),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            print(f"[{index}/{len(rows)}] {case_id}: success")
        except Exception as exc:
            existing[case_id] = {
                "id": case_id,
                "backend": "qwen_sft_compact",
                "model": args.model_path,
                "adapter_path": str(args.adapter_path),
                "prompt_version": PROMPT_VERSION,
                "split": args.split,
                "status": "error",
                "prediction": None,
                "raw_output": raw,
                "error": str(exc),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            print(f"[{index}/{len(rows)}] {case_id}: error: {exc}")
        with args.output.open("w", encoding="utf-8") as handle:
            for item_id in ordered_ids:
                if item_id in existing:
                    handle.write(json.dumps(existing[item_id], ensure_ascii=False) + "\n")

    print(f"output={args.output}")
    try:
        from eval_sft_compact import evaluate_predictions

        report, badcases = evaluate_predictions(
            args.output,
            report_dir=ROOT / "reports",
            tag=f"qwen25_1.5b_lora_{args.split}",
        )
        print(f"report={report}")
        print(f"badcases={badcases}")
    except Exception as exc:
        print(f"report generation failed: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
