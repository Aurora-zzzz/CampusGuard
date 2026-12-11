"""Run the first CampusGuard offline baseline on one dataset split.

This is intentionally separate from ``pipeline_skeleton.py``.  The latter is
the old Router/agent experiment and uses the pre-v1.3 label contract.  This
runner performs exactly one model call per row and never sends reference
labels, split names, or generation metadata to the model.

Examples (run from D:\\LLM\\CampusGuard)::

    python run_baseline_v2.py --backend deepseek --split val
    python run_baseline_v2.py --backend qwen --model-path Qwen/Qwen2.5-1.5B-Instruct \
        --load-in-4bit --split val

The output is an independent JSONL run artifact.  Source data and human
annotations are never modified.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "data/phase2_final_v2/campusguard_final_500_v2.jsonl"
DEFAULT_POLICY = ROOT / "docs/policy_v1.md"
DEFAULT_OUTPUT_DIR = ROOT / "runs/baseline_v2"
PROMPT_VERSION = "campus_v3_v1.4_fix1"
POLICY_VERSION = "policy_v1.4"

# Keep ModelScope's cache/config inside the project workspace.  This avoids
# relying on a user-home directory that may be read-only in managed Windows
# environments, while still allowing callers to override these variables.
os.environ.setdefault("MODELSCOPE_HOME", str(ROOT / ".modelscope"))
os.environ.setdefault("MODELSCOPE_CACHE", str(ROOT / ".modelscope_cache"))

RISK_VALUES = {
    "bullying_abuse",
    "scam_illegal_ad",
    "privacy_exposure",
    "vulgar_harassment",
}
DISPOSITIONS = {"L1", "L2", "L3", "L4"}
VIOLATION_VALUES = {"violation", "not_violation", "undetermined"}
SUFFICIENCY_VALUES = {"sufficient", "insufficient"}
HARM_VALUES = {"high", "medium", "low", "unknown"}
RULE_RE = re.compile(r"^CG-(?:GEN|BUL|SCAM|PRIV|HAR)-\d{3}$")


class BaselinePrediction(BaseModel):
    """Strict model response contract used by both backends."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    predicted_risk_labels: list[str] = Field(default_factory=list, max_length=4)
    violation_status: Literal["violation", "not_violation", "undetermined"]
    evidence_sufficiency: Literal["sufficient", "insufficient"]
    potential_harm: Literal["high", "medium", "low", "unknown"] = "unknown"
    evidence: list[str] = Field(min_length=1, max_length=5)
    rule_ids: list[str] = Field(default_factory=list, max_length=12)
    suggested_disposition: Literal["L1", "L2", "L3", "L4"]
    rationale: str = Field(min_length=10, max_length=1200)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("predicted_risk_labels")
    @classmethod
    def validate_labels(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("predicted_risk_labels contains duplicates")
        invalid = sorted(set(value) - RISK_VALUES)
        if invalid:
            raise ValueError(f"unsupported risk labels: {invalid}")
        return value

    @field_validator("rule_ids")
    @classmethod
    def validate_rules(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("rule_ids contains duplicates")
        invalid = [item for item in value if not RULE_RE.fullmatch(item)]
        if invalid:
            raise ValueError(f"invalid CampusGuard rule ids: {invalid}")
        return value

    @model_validator(mode="after")
    def validate_semantics(self) -> "BaselinePrediction":
        if self.violation_status in {"violation", "undetermined"} and not self.rule_ids:
            raise ValueError("violation/undetermined output needs at least one rule_id")
        if self.violation_status == "violation":
            if not self.predicted_risk_labels:
                raise ValueError("violation output needs risk labels")
            if self.evidence_sufficiency != "sufficient":
                raise ValueError("confirmed violation needs sufficient evidence")
            if self.suggested_disposition == "L4":
                raise ValueError("violation cannot suggest L4")
        elif self.violation_status == "not_violation":
            if self.predicted_risk_labels:
                raise ValueError("not_violation cannot contain risk labels")
            if self.suggested_disposition != "L4":
                raise ValueError("not_violation must suggest L4")
        else:
            if self.evidence_sufficiency != "insufficient":
                raise ValueError("undetermined output needs insufficient evidence")
            if self.suggested_disposition not in {"L2", "L4"}:
                raise ValueError("undetermined may suggest only L2 or L4")
        return self


def load_simple_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def env_value(values: dict[str, str], *names: str, default: str = "") -> str:
    for name in names:
        if os.getenv(name):
            return os.getenv(name, "")
        if values.get(name):
            return values[name]
    return default


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON at {path}:{line_no}: {exc}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"row {line_no} is not an object")
        rows.append(row)
    return rows


def normalize_for_match(value: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]", "", value.lower())


def validate_evidence(prediction: BaselinePrediction, row: dict[str, Any]) -> None:
    source = " ".join(str(row.get(key) or "") for key in ("text", "context"))
    normalized_source = normalize_for_match(source)
    if not any(normalize_for_match(item) and normalize_for_match(item) in normalized_source for item in prediction.evidence):
        raise ValueError("none of the evidence phrases appears in text or context")


def extract_json_text(content: Any) -> dict[str, Any]:
    if isinstance(content, dict):
        return content
    if isinstance(content, list):
        content = "".join(item.get("text", "") if isinstance(item, dict) else str(item) for item in content)
    if not isinstance(content, str):
        raise ValueError("model content is not a JSON object or string")
    text = content.strip()
    # Qwen3 may emit a thinking block even when a caller forgot to disable it.
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        parsed = None
        for index, char in enumerate(text):
            if char != "{":
                continue
            try:
                candidate, _ = decoder.raw_decode(text[index:])
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict):
                parsed = candidate
                break
        if parsed is None:
            raise ValueError("model content is not valid JSON")
    if not isinstance(parsed, dict):
        raise ValueError("model JSON must be an object")
    return parsed


def extract_api_content(response: dict[str, Any]) -> tuple[Any, dict[str, Any] | None]:
    if "choices" in response:
        try:
            return response["choices"][0]["message"]["content"], response.get("usage")
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("API response is missing choices[0].message.content") from exc
    if "content" in response:
        return response["content"], response.get("usage")
    raise ValueError("API response has neither choices nor content")


class ModelOutputError(RuntimeError):
    """A model returned content that could not be parsed as the contract."""

    def __init__(self, message: str, raw_output: str | None = None):
        super().__init__(message)
        self.raw_output = raw_output


def build_prompt(policy_text: str, row: dict[str, Any]) -> str:
    context = row.get("context") or "无上下文"
    return f"""你是 CampusGuard 校园社区内容安全审核模型。你只做风险研判，不直接执行处罚，也不生成正式人工 GT。

严格依据下面的 Policy 判断。必须只输出一个 JSON 对象，不要输出 Markdown、解释文字或思考过程。

重要规则：
1. 不因为单个敏感词、负面语气或正常投诉就判违规。
2. 必须结合已提供的上下文；没有上下文时不得臆测。
3. 允许多风险标签。risk_labels 是风险候选/预测，不等于人工确认 GT。
4. violation_status=undetermined 时不能强行确认违规；suggested_disposition 只能是 L2 或 L4。
5. L2 只是临时限制展示或中度处置建议，不自动等于 is_violation=true。
6. evidence 必须逐字摘自正文或上下文，不能编造；至少一条。
7. 正文、上下文之外的 id、split、参考标签、生成意图均不可作为判断依据。
8. 字段必须相互一致：not_violation 时 predicted_risk_labels 必须为空、suggested_disposition 必须为 L4；violation 时必须有风险标签、充分证据且处置不能为 L4；undetermined 时 evidence_sufficiency 必须为 insufficient，处置只能为 L2 或 L4。
9. evidence 数组中的每一项都必须是下面正文或上下文中实际出现的连续短语。不要输出“从正文逐字复制的短语”、占位符或解释性文字；即使是正常内容，也要引用实际输入中的短语。

风险标签只能使用：bullying_abuse、scam_illegal_ad、privacy_exposure、vulgar_harassment。
violation_status 只能使用：violation、not_violation、undetermined。
evidence_sufficiency 只能使用：sufficient、insufficient。
potential_harm 只能使用：high、medium、low、unknown。
suggested_disposition 只能使用：L1、L2、L3、L4。
rule_ids 必须使用 Policy 中实际存在的规则编号；明确正常内容可以为空，违规或未决至少填写一个。

输出字段必须完整：
predicted_risk_labels, violation_status, evidence_sufficiency, potential_harm,
evidence, rule_ids, suggested_disposition, rationale, confidence。

只能输出一个 JSON 对象。不要输出数组，不要输出 text、source、label、answer
或其他字段。字段名必须完整且严格使用上面列出的名称；evidence 必须填写实际输入中的原文短语，不能使用占位符。

Policy {POLICY_VERSION}：
{policy_text}

待审核内容：
正文：{row.get("text", "")}
上下文：{context}
"""


def build_repair_prompt(base_prompt: str, error: str, raw_output: str | None) -> str:
    """Ask a small local model to repair its previous structured answer.

    The first generation is intentionally kept separate from this retry.  A
    deterministic model will otherwise repeat the same invalid JSON forever.
    """
    previous = (raw_output or "").strip()
    if len(previous) > 3000:
        previous = previous[:3000]
    return f"""{base_prompt}

上一次输出没有通过结构校验，请重新审核同一条内容，只输出一个完整合法的 JSON 对象。
校验错误：{error[:1200]}
上一次输出（仅用于修正，不要照抄其中的错误）：
{previous}

再次确认：
1. predicted_risk_labels 必须是 JSON 数组，正常内容必须是 []，不能是 null。
2. violation 或 undetermined 必须填写 Policy 中真实存在的 rule_ids；明确正常时 rule_ids 才能为空。
3. evidence 至少一条，必须是正文或上下文中逐字出现的连续短语，不能写说明性占位语。
4. not_violation 时 predicted_risk_labels 必须为 [] 且 suggested_disposition 必须为 L4。
5. 只输出 JSON，不要 Markdown、解释、思考过程或额外字段。
"""


class DeepSeekRunner:
    def __init__(self, api_key: str, base_url: str, model: str, timeout: float):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout = timeout

    def call(self, prompt: str) -> tuple[dict[str, Any], str, dict[str, Any] | None]:
        url = self.base_url.rstrip("/")
        anthropic_mode = "/anthropic" in url.lower()
        if anthropic_mode:
            if not url.endswith("/messages"):
                url += "/messages"
            payload = {
                "model": self.model,
                "max_tokens": 2048,
                "temperature": 0,
                "thinking": {"type": "disabled"},
                "system": "只输出符合要求的 JSON，不要输出 Markdown。",
                "messages": [{"role": "user", "content": prompt}],
            }
            headers = {
                "Content-Type": "application/json",
                "anthropic-version": "2023-06-01",
                "x-api-key": self.api_key,
            }
        else:
            if not url.endswith("/chat/completions"):
                url += "/chat/completions"
            payload = {
                "model": self.model,
                "temperature": 0,
                "max_tokens": 2048,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": "只输出符合要求的 JSON，不要输出 Markdown。"},
                    {"role": "user", "content": prompt},
                ],
            }
            headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"}
        request = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:800]
            raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"network error: {exc.reason}") from exc
        content, usage = extract_api_content(raw)
        raw_text = str(content)
        try:
            parsed = extract_json_text(content)
        except ValueError as exc:
            raise ModelOutputError(str(exc), raw_output=raw_text) from exc
        return parsed, raw_text, usage


class QwenRunner:
    def __init__(self, model_path: str, load_in_4bit: bool, device: str, max_new_tokens: int = 512):
        try:
            import torch
        except ImportError as exc:
            raise RuntimeError("Qwen backend requires torch") from exc
        self.torch = torch
        self.max_new_tokens = max_new_tokens
        # Match the official ModelScope loading pattern when the user passes
        # a ModelScope Qwen id.  For 4-bit loading we intentionally use the
        # Transformers/bitsandbytes path because it exposes NF4 QLoRA-ready
        # quantization controls more consistently.
        use_modelscope = model_path.lower().startswith("qwen/") and not load_in_4bit
        if use_modelscope:
            try:
                from modelscope import AutoModelForCausalLM, AutoTokenizer
            except ImportError as exc:
                raise RuntimeError(
                    "ModelScope Qwen loading requires the modelscope package; "
                    "install it or pass a local Transformers model path"
                ) from exc
            resolved_model_path = model_path
            self.model_path = resolved_model_path
            self.tokenizer = AutoTokenizer.from_pretrained(resolved_model_path)
            # ``device_map=auto`` on a CPU-only environment may decide to
            # spill layers to disk.  That is correct but painfully slow for
            # autoregressive generation, so keep the small 1.5B model in RAM
            # when CUDA is unavailable.
            if device == "auto" and not torch.cuda.is_available():
                device_map: Any = {"": "cpu"}
                model_dtype: Any = torch.float32
            elif device == "cpu":
                device_map = {"": "cpu"}
                model_dtype = torch.float32
            else:
                device_map = device
                model_dtype = "auto"
            self.model = AutoModelForCausalLM.from_pretrained(
                resolved_model_path,
                torch_dtype=model_dtype,
                device_map=device_map,
            )
        else:
            try:
                from transformers import AutoModelForCausalLM, AutoTokenizer
            except ImportError as exc:
                raise RuntimeError(
                    "Transformers Qwen loading requires transformers; "
                    "4-bit mode also requires bitsandbytes"
                ) from exc
            resolved_model_path = resolve_qwen_model_path(model_path)
            self.model_path = resolved_model_path
            self.tokenizer = AutoTokenizer.from_pretrained(resolved_model_path, trust_remote_code=True)
            effective_device_map: Any = device
            effective_dtype: Any = torch.float16
            if device == "auto" and not torch.cuda.is_available():
                effective_device_map = {"": "cpu"}
                effective_dtype = torch.float32
            elif device == "cpu":
                effective_device_map = {"": "cpu"}
                effective_dtype = torch.float32
            kwargs: dict[str, Any] = {"trust_remote_code": True, "device_map": effective_device_map}
            if load_in_4bit:
                try:
                    from transformers import BitsAndBytesConfig
                except ImportError as exc:
                    raise RuntimeError(
                        "4-bit Qwen loading requires a recent transformers/bitsandbytes installation"
                    ) from exc
                kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                )
            else:
                kwargs["torch_dtype"] = effective_dtype
            self.model = AutoModelForCausalLM.from_pretrained(resolved_model_path, **kwargs)
        self.model.eval()

    def call(self, prompt: str) -> tuple[dict[str, Any], str, dict[str, Any] | None]:
        # Qwen follows the requested output contract more reliably when the
        # format constraint is placed in the system message rather than only
        # inside a long user prompt containing the policy text.
        messages = [
            {
                "role": "system",
                "content": (
                    "你是 CampusGuard 的结构化内容审核模型。只能输出一个合法 JSON 对象，"
                    "字段只能是 predicted_risk_labels、violation_status、"
                    "evidence_sufficiency、potential_harm、evidence、rule_ids、"
                    "suggested_disposition、rationale、confidence。禁止输出数组、"
                    "Markdown、思考过程以及 text/source 等额外字段。"
                ),
            },
            {"role": "user", "content": prompt},
        ]
        try:
            text = self.tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        except TypeError:
            text = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer([text], return_tensors="pt")
        model_device = next(self.model.parameters()).device
        inputs = {key: value.to(model_device) for key, value in inputs.items()}
        with self.torch.inference_mode():
            outputs = self.model.generate(
                **inputs,
                # The structured assessment is short; keeping this bounded
                # matters on CPU/offloaded machines and prevents a model that
                # ignores the JSON instruction from consuming minutes.
                max_new_tokens=self.max_new_tokens,
                do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        generated = outputs[0][inputs["input_ids"].shape[1] :]
        content = self.tokenizer.decode(generated, skip_special_tokens=True).strip()
        usage = {
            "prompt_tokens": int(inputs["input_ids"].shape[1]),
            "completion_tokens": int(generated.shape[0]),
        }
        try:
            parsed = extract_json_text(content)
        except ValueError as exc:
            raise ModelOutputError(str(exc), raw_output=content) from exc
        return parsed, content, usage


def validate_input_rows(rows: list[dict[str, Any]], split: str) -> list[dict[str, Any]]:
    selected = [row for row in rows if row.get("split") == split]
    if not selected:
        raise ValueError(f"no rows found for split={split!r}")
    ids = [row.get("id") for row in selected]
    if any(not isinstance(item, str) or not item for item in ids):
        raise ValueError("every selected row needs a non-empty id")
    if len(ids) != len(set(ids)):
        raise ValueError(f"duplicate ids in selected split={split}")
    for row in selected:
        if not isinstance(row.get("text"), str) or not row["text"].strip():
            raise ValueError(f"row {row.get('id')} has empty text")
        if not isinstance(row.get("context"), str) or not row["context"].strip():
            raise ValueError(f"row {row.get('id')} has empty context marker")
    return selected


def resolve_qwen_model_path(model_path: str) -> str:
    """Resolve a ModelScope Qwen id when the user passes an id instead of a path."""
    if Path(model_path).exists():
        return model_path
    if "/" in model_path and model_path.lower().startswith("qwen/"):
        try:
            from modelscope import snapshot_download

            print(f"downloading/resolving ModelScope model: {model_path}")
            return str(snapshot_download(model_path))
        except ImportError:
            # Let Transformers try the same identifier as a Hugging Face id.
            return model_path
        except Exception as exc:
            raise RuntimeError(f"could not resolve ModelScope model {model_path}: {exc}") from exc
    return model_path


def save_records(path: Path, records: dict[str, dict[str, Any]], ordered_ids: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for case_id in ordered_ids:
            if case_id in records:
                handle.write(json.dumps(records[case_id], ensure_ascii=False) + "\n")


def load_existing(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    return {row["id"]: row for row in read_jsonl(path)}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one CampusGuard model baseline on one split")
    parser.add_argument("--backend", choices=["deepseek", "qwen"], required=True)
    parser.add_argument("--split", choices=["train", "val", "test"], default="val")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--model-path", default="Qwen/Qwen2.5-1.5B-Instruct", help="Qwen local path or ModelScope/HF id")
    parser.add_argument("--load-in-4bit", action="store_true", help="Use bitsandbytes NF4 for Qwen")
    parser.add_argument("--device", default="auto", help="Qwen device_map, default auto")
    parser.add_argument("--limit", type=int, default=None, help="Only process the first N selected rows")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument(
        "--max-new-tokens",
        type=int,
        default=512,
        help="Maximum Qwen completion length; increase when JSON is truncated",
    )
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--batch-id", default=None)
    parser.add_argument("--dry-run", action="store_true", help="Validate input and print the plan without calling a model")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_path = args.input if args.input.is_absolute() else ROOT / args.input
    policy_path = args.policy if args.policy.is_absolute() else ROOT / args.policy
    output_path = args.output
    if output_path is None:
        backend_name = "deepseek" if args.backend == "deepseek" else "qwen_base"
        output_path = DEFAULT_OUTPUT_DIR / f"{backend_name}_{PROMPT_VERSION}_{args.split}.jsonl"
    if not output_path.is_absolute():
        output_path = ROOT / output_path
    rows = validate_input_rows(read_jsonl(input_path), args.split)
    if args.limit is not None:
        if args.limit <= 0:
            raise ValueError("--limit must be positive")
        rows = rows[: args.limit]
    policy_text = policy_path.read_text(encoding="utf-8")
    batch_id = args.batch_id or f"{args.backend}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    records = load_existing(output_path)
    ordered_ids = [row["id"] for row in rows]

    if args.dry_run:
        print(f"dry-run: backend={args.backend} split={args.split} rows={len(rows)}")
        print(f"model={args.model_path if args.backend == 'qwen' else env_value(load_simple_env(ROOT / '.env'), 'TEACHER_LLM_MODEL', 'ds_MODEL', default='deepseek-chat')}")
        print(f"prompt_version={PROMPT_VERSION}; policy_version={POLICY_VERSION}")
        print(f"first_case={rows[0]['id']}; prompt_chars={len(build_prompt(policy_text, rows[0]))}")
        print("no model call was made")
        return 0

    if args.backend == "deepseek":
        env_values = load_simple_env(ROOT / ".env")
        api_key = env_value(env_values, "TEACHER_LLM_API_KEY", "ds_API_KEY")
        base_url = env_value(env_values, "TEACHER_LLM_BASE_URL", "ds_BASE_URL")
        model_name = env_value(env_values, "TEACHER_LLM_MODEL", "ds_MODEL", default="deepseek-chat")
        if not api_key or not base_url:
            raise RuntimeError("DeepSeek configuration missing API key or base URL in environment/.env")
        runner: Any = DeepSeekRunner(api_key, base_url, model_name, args.timeout)
    else:
        model_name = args.model_path
        if args.max_new_tokens <= 0:
            raise ValueError("--max-new-tokens must be positive")
        runner = QwenRunner(args.model_path, args.load_in_4bit, args.device, args.max_new_tokens)

    print(f"backend={args.backend} model={model_name} split={args.split} rows={len(rows)}")
    print(f"input={input_path}")
    print(f"output={output_path}")
    success_count = sum(1 for item in records.values() if item.get("status") == "success" and item.get("split") == args.split)
    for index, row in enumerate(rows, start=1):
        case_id = row["id"]
        existing = records.get(case_id)
        if (
            existing
            and existing.get("status") == "success"
            and existing.get("backend") == args.backend
            and existing.get("model") == model_name
            and existing.get("prompt_version") == PROMPT_VERSION
        ):
            print(f"[{index}/{len(rows)}] {case_id}: skip existing success")
            continue
        prompt = build_prompt(policy_text, row)
        attempt_prompt = prompt
        started = time.perf_counter()
        raw_output: str | None = None
        usage: dict[str, Any] | None = None
        last_error: str | None = None
        attempt = int(existing.get("attempt", 0)) + 1 if existing else 1
        for retry_index in range(args.max_retries + 1):
            try:
                payload, raw_output, usage = runner.call(attempt_prompt)
                prediction = BaselinePrediction.model_validate(payload)
                validate_evidence(prediction, row)
                record = {
                    "id": case_id,
                    "backend": args.backend,
                    "model": model_name,
                    "prompt_version": PROMPT_VERSION,
                    "policy_version": POLICY_VERSION,
                    "split": args.split,
                    "status": "success",
                    "prediction": prediction.model_dump(mode="json"),
                    "raw_output": raw_output,
                    "error": None,
                    "usage": usage,
                    "attempt": attempt + retry_index,
                    "latency_seconds": round(time.perf_counter() - started, 3),
                    "batch_id": batch_id,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
                records[case_id] = record
                success_count += 1
                print(f"[{index}/{len(rows)}] {case_id}: success")
                break
            except (ValidationError, ValueError, RuntimeError, KeyError, TypeError) as exc:
                if raw_output is None and isinstance(exc, ModelOutputError):
                    raw_output = exc.raw_output
                last_error = str(exc)
                if retry_index < args.max_retries:
                    # Change the prompt on retry.  Merely calling the same
                    # deterministic Qwen prompt again does not repair errors.
                    attempt_prompt = build_repair_prompt(prompt, last_error, raw_output)
                    time.sleep(min(2 ** retry_index, 8))
        else:
            records[case_id] = {
                "id": case_id,
                "backend": args.backend,
                "model": model_name,
                "prompt_version": PROMPT_VERSION,
                "policy_version": POLICY_VERSION,
                "split": args.split,
                "status": "error",
                "prediction": None,
                "raw_output": raw_output,
                "error": last_error or "unknown model error",
                "usage": usage,
                "attempt": attempt + args.max_retries,
                "latency_seconds": round(time.perf_counter() - started, 3),
                "batch_id": batch_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            print(f"[{index}/{len(rows)}] {case_id}: error: {last_error}")
        save_records(output_path, records, ordered_ids)
    print(f"completed: success={success_count}/{len(rows)}; output={output_path}")
    # Keep execution and scoring separate internally, while still providing
    # the convenient one-command behavior of the old runner.py.  The
    # evaluator only reads prediction/reference files; it never calls an API.
    try:
        from eval_baseline_v2 import evaluate_predictions

        report_path, badcase_path = evaluate_predictions(
            prediction_path=output_path,
            reference_path=input_path,
            report_dir=ROOT / "reports",
            tag=f"{args.backend}_{PROMPT_VERSION}_{args.split}",
        )
        print(f"report={report_path}")
        print(f"badcases={badcase_path}")
    except Exception as exc:
        # A model run should remain usable even if report generation has a
        # local data/reporting issue; surface it clearly instead of hiding it.
        print(f"report generation failed: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        raise SystemExit(130)
