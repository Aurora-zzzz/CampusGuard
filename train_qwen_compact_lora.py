"""Train a compact QLoRA adapter for the CampusGuard label/disposition task.

This script consumes data/sft/train_compact_v1.jsonl produced by
prepare_sft_compact.py. Only the assistant portion contributes to loss; the
case_id and label_source metadata are never included in the model prompt.
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "data/sft/train_compact_v1.jsonl"
DEFAULT_OUTPUT = ROOT / "runs/qwen25_1.5b_campus_lora"
os.environ.setdefault("MODELSCOPE_HOME", str(ROOT / ".modelscope"))
os.environ.setdefault("MODELSCOPE_CACHE", str(ROOT / ".modelscope_cache"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig") as handle:
        for line_no, line in enumerate(handle, start=1):
            if line.strip():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError(f"line {line_no} is not an object")
                rows.append(value)
    return rows


def resolve_model(model_path: str) -> str:
    if Path(model_path).exists():
        return model_path
    if model_path.lower().startswith("qwen/"):
        from modelscope import snapshot_download

        return str(snapshot_download(model_path))
    return model_path


@dataclass
class EncodedExample:
    input_ids: list[int]
    labels: list[int]
    attention_mask: list[int]


def encode_rows(rows: list[dict[str, Any]], tokenizer: Any, max_length: int) -> list[EncodedExample]:
    encoded: list[EncodedExample] = []
    for row in rows:
        messages = row.get("messages")
        if not isinstance(messages, list) or len(messages) != 3:
            raise ValueError(f"{row.get('case_id')}: expected system/user/assistant messages")
        prompt_messages = messages[:2]
        full_messages = messages
        prompt_text = tokenizer.apply_chat_template(
            prompt_messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        full_text = tokenizer.apply_chat_template(
            full_messages,
            tokenize=False,
            add_generation_prompt=False,
        )
        prompt_ids = tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
        full_ids = tokenizer(
            full_text,
            add_special_tokens=False,
            truncation=True,
            max_length=max_length,
        )["input_ids"]
        if len(full_ids) <= len(prompt_ids):
            raise ValueError(f"{row.get('case_id')}: assistant target was truncated away")
        prompt_len = min(len(prompt_ids), len(full_ids) - 1)
        labels = [-100] * prompt_len + full_ids[prompt_len:]
        encoded.append(
            EncodedExample(
                input_ids=full_ids,
                labels=labels,
                attention_mask=[1] * len(full_ids),
            )
        )
    return encoded


class CausalCollator:
    def __init__(self, tokenizer: Any):
        self.pad_id = tokenizer.pad_token_id
        if self.pad_id is None:
            self.pad_id = tokenizer.eos_token_id

    def __call__(self, features: list[EncodedExample]) -> dict[str, Any]:
        import torch

        width = max(len(item.input_ids) for item in features)
        input_ids: list[list[int]] = []
        labels: list[list[int]] = []
        attention_mask: list[list[int]] = []
        for item in features:
            padding = width - len(item.input_ids)
            input_ids.append(item.input_ids + [self.pad_id] * padding)
            labels.append(item.labels + [-100] * padding)
            attention_mask.append(item.attention_mask + [0] * padding)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
            "attention_mask": torch.tensor(attention_mask, dtype=torch.long),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Train CampusGuard compact QLoRA adapter")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--model-path", default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--rank", type=int, default=8)
    parser.add_argument("--alpha", type=int, default=16)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        Trainer,
        TrainingArguments,
        set_seed,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("QLoRA requires a CUDA-enabled GPU in the current environment")

    rows = read_jsonl(args.data)
    if not rows:
        raise ValueError(f"no SFT rows found: {args.data}")
    ids = [row.get("case_id") for row in rows]
    if any(not isinstance(item, str) or not item for item in ids):
        raise ValueError("every row needs a case_id")
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate case_id in SFT data")

    set_seed(args.seed)
    resolved = resolve_model(args.model_path)
    compute_dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    quant_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=compute_dtype,
    )
    tokenizer = AutoTokenizer.from_pretrained(resolved, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        resolved,
        quantization_config=quant_config,
        device_map="auto",
        torch_dtype=compute_dtype,
        trust_remote_code=True,
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model)
    lora_config = LoraConfig(
        r=args.rank,
        lora_alpha=args.alpha,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()
    encoded = encode_rows(rows, tokenizer, args.max_length)

    class ListDataset:
        def __len__(self) -> int:
            return len(encoded)

        def __getitem__(self, index: int) -> EncodedExample:
            return encoded[index]

    use_bf16 = compute_dtype == torch.bfloat16
    # Transformers versions bundled by managed servers do not always expose
    # the same TrainingArguments fields.  Use the stable warmup_steps option
    # and drop optional fields that this server's version does not support.
    training_kwargs = {
        "output_dir": str(args.output_dir),
        "num_train_epochs": args.epochs,
        "per_device_train_batch_size": args.batch_size,
        "gradient_accumulation_steps": args.gradient_accumulation,
        "learning_rate": args.learning_rate,
        "warmup_steps": 0,
        "lr_scheduler_type": "cosine",
        "logging_steps": 5,
        "save_strategy": "epoch",
        "save_total_limit": 2,
        "report_to": "none",
        "remove_unused_columns": False,
        "gradient_checkpointing": True,
        "fp16": not use_bf16,
        "bf16": use_bf16,
        "optim": "paged_adamw_8bit",
        "seed": args.seed,
    }
    supported = inspect.signature(TrainingArguments.__init__).parameters
    training_args = TrainingArguments(
        **{key: value for key, value in training_kwargs.items() if key in supported}
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=ListDataset(),
        data_collator=CausalCollator(tokenizer),
    )
    result = trainer.train()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": args.model_path,
        "resolved_model": resolved,
        "data": str(args.data),
        "records": len(rows),
        "label_source": "synthetic_reference",
        "epochs": args.epochs,
        "rank": args.rank,
        "alpha": args.alpha,
        "learning_rate": args.learning_rate,
        "batch_size": args.batch_size,
        "gradient_accumulation": args.gradient_accumulation,
        "max_length": args.max_length,
        "seed": args.seed,
        "train_loss": result.training_loss,
        "case_ids": ids,
    }
    (args.output_dir / "training_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"adapter={args.output_dir}")
    print(f"records={len(rows)}")
    print(f"train_loss={result.training_loss}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
