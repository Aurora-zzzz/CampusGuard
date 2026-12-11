import argparse
import json
from pathlib import Path

import httpx

from app.config import Config
from app.llm_client import extract_json
from app.schemas import Stage1TriageResult
from eval.runner import save_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    config = Config.load()
    key = config.api_key.get_secret_value()
    if not key or args.output.exists():
        raise SystemExit("Probe requires a configured key and a new output file.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model": config.model, "max_tokens": 180, "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "只返回 JSON：is_likely_safe 布尔值、risk_score 0到1、candidate_domains 数组、brief_cue 短字符串。"},
            {"role": "user", "content": "合成测试：明天图书馆九点开门。"},
        ],
    }
    rows = []
    with httpx.Client(timeout=config.timeout_s, trust_env=False, headers={"Authorization": f"Bearer {key}"}) as client:
        for parameter in ({}, {"enable_thinking": False}):
            row = dict(parameter=parameter, http_status=None, finish_reason=None, reasoning_content_present=None,
                       reasoning_tokens=None, json_valid=False, schema_valid=False, input_tokens=None, output_tokens=None)
            try:
                response = client.post(config.base_url.rstrip("/") + "/chat/completions", json={**payload, **parameter})
                row["http_status"] = response.status_code
                if response.is_success:
                    body = response.json()
                    choice = body["choices"][0]
                    message = choice["message"]
                    usage = body.get("usage") or {}
                    details = usage.get("completion_tokens_details") or {}
                    row.update(finish_reason=choice.get("finish_reason"), reasoning_tokens=details.get("reasoning_tokens"),
                               reasoning_content_present=bool(message.get("reasoning_content")),
                               input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"))
                    obj = extract_json(message.get("content") or "")
                    row["json_valid"] = True
                    Stage1TriageResult.model_validate(obj)
                    row["schema_valid"] = True
            except (httpx.RequestError, ValueError, KeyError, IndexError, TypeError) as error:
                row["error_type"] = type(error).__name__
            rows.append(row)
            save_json(args.output, {"model": config.model, "max_tokens": 180, "requests": len(rows), "results": rows})
    default, disabled = rows
    explicit_zero = disabled["reasoning_tokens"] == 0
    observed_difference = (default["reasoning_content_present"] or (default["reasoning_tokens"] or 0) > 0)
    use_a = (disabled["schema_valid"] and disabled["finish_reason"] == "stop"
             and disabled["reasoning_content_present"] is False
             and (explicit_zero or (disabled["reasoning_tokens"] is None and observed_difference)))
    result = {"model": config.model, "max_tokens": 180, "requests": 2, "profile": "A" if use_a else "B", "results": rows}
    save_json(args.output, result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
