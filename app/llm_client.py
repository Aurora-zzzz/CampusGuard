import json
import re
from dataclasses import dataclass
from time import perf_counter
from typing import Generic, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Config
from app.schemas import NodeCost


T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMCallResult(Generic[T]):
    parsed: T | None
    error_code: str | None
    parse_repaired: bool
    request_count: int
    costs: list[NodeCost]


def extract_json(text: str):
    text = text.strip()
    if text.startswith("{"):
        return json.JSONDecoder().raw_decode(text)[0]
    first = text.find("{")
    if first == -1:
        raise ValueError("missing JSON object")
    return json.JSONDecoder().raw_decode(text[first:])[0]


def repair_summary(text: str) -> str:
    # Keep only structural punctuation. The original request remains in context.
    return re.sub(r'[^{}\[\]:,"]+', "…", text[:512])


def schema_errors(error: ValidationError, schema: type[BaseModel]) -> str:
    return ", ".join(
        f"{item['loc'][0] if item['loc'] and item['loc'][0] in schema.model_fields else 'root'}:{item['type']}"
        for item in error.errors(include_url=False, include_context=False, include_input=False)[:8]
    )


class LLMClient:
    def __init__(self, config: Config, *, transport: httpx.AsyncBaseTransport | None = None):
        self.config = config
        self.transport = transport

    async def complete_json_with_repair(
        self, system_prompt: str, user_prompt: str, schema_cls: type[T], max_tokens: int, *, node: str = "llm",
    ) -> LLMCallResult[T]:
        costs: list[NodeCost] = []
        config = self.config
        key = config.api_key.get_secret_value()
        if not key and self.transport is None:
            return LLMCallResult(None, "missing_api_key", False, 0, costs)
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]
        async with httpx.AsyncClient(
            transport=self.transport, timeout=config.timeout_s, trust_env=False,
            headers={"Authorization": f"Bearer {key}"} if key else {},
        ) as http:
            for attempt in (1, 2):
                metric = NodeCost(node=node, attempt=attempt, latency_ms=0)
                costs.append(metric)
                start = perf_counter()
                try:
                    response = await http.post(config.base_url.rstrip("/") + "/chat/completions", json={
                        "model": config.model, "messages": messages, "temperature": 0.0,
                        "max_tokens": max_tokens, "response_format": {"type": "json_object"},
                        **config.thinking_parameters,
                    })
                    response.raise_for_status()
                except httpx.TimeoutException:
                    return LLMCallResult(None, "timeout", False, len(costs), costs)
                except httpx.HTTPStatusError:
                    return LLMCallResult(None, "http_error", False, len(costs), costs)
                except (httpx.RequestError, httpx.InvalidURL):
                    return LLMCallResult(None, "network_error", False, len(costs), costs)
                finally:
                    metric.latency_ms = (perf_counter() - start) * 1000
                try:
                    body = response.json()
                    usage = body.get("usage") or {}
                    if isinstance(usage, dict):
                        for field, name in (("input_tokens", "prompt_tokens"), ("output_tokens", "completion_tokens")):
                            value = usage.get(name)
                            if type(value) is int and value >= 0:
                                setattr(metric, field, value)
                        details = usage.get("completion_tokens_details")
                        reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
                        if type(reasoning) is int and reasoning >= 0:
                            metric.reasoning_tokens = reasoning
                    metric.cost_cny = (metric.input_tokens * config.input_cny_per_million
                                       + metric.output_tokens * config.output_cny_per_million) / 1_000_000
                    choice = body["choices"][0]
                    finish = choice.get("finish_reason")
                    metric.finish_reason = finish if isinstance(finish, str) else None
                    content = "" if finish == "length" else choice["message"]["content"]
                    if content is None:
                        content = ""
                    if not isinstance(content, str):
                        raise ValueError("invalid content")
                except (ValueError, KeyError, TypeError, IndexError, AttributeError):
                    return LLMCallResult(None, "provider_response_error", False, len(costs), costs)
                try:
                    if metric.finish_reason == "length":
                        raise ValueError("output truncated")
                    parsed = schema_cls.model_validate(extract_json(content))
                    return LLMCallResult(parsed, None, attempt == 2, len(costs), costs)
                except ValidationError as error:
                    code, detail = "schema_error", schema_errors(error, schema_cls)
                except ValueError:
                    code, detail = (("truncated_output", "output reached the token limit")
                                    if metric.finish_reason == "length" else ("json_error", "invalid JSON object"))
                if attempt == 1:
                    fields = json.dumps(schema_cls.model_json_schema(), ensure_ascii=False)
                    messages = [*messages, {"role": "user", "content": (
                        f"请修复输出，只返回一个合法 JSON 对象。错误：{detail}。"
                        f"上次结构摘要：{repair_summary(content)}。JSON Schema：{fields}"
                    )}]
                else:
                    return LLMCallResult(None, code, False, len(costs), costs)
        raise AssertionError("unreachable")
