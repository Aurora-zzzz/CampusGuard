import asyncio
import json

import httpx
import pytest

from app.schemas import Stage1TriageResult
from app.config import Config
from app.llm_client import LLMClient


def invoke(client):
    return asyncio.run(client.complete_json_with_repair("system", "case", Stage1TriageResult, 180))


def test_markdown_json_and_usage(mock_client, triage):
    content = "说明\n```json\n" + json.dumps(triage) + "\n```\n结束"
    client, requests = mock_client(content)
    result = invoke(client)
    assert result.parsed.is_likely_safe and not result.parse_repaired and result.request_count == 1
    assert requests[0]["response_format"] == {"type": "json_object"}
    assert requests[0]["temperature"] == 0 and requests[0]["max_tokens"] == 180
    assert result.costs[0].latency_ms >= 0 and result.costs[0].cost_cny == pytest.approx(0.00006)


@pytest.mark.parametrize("first", ["raw secret-token", {"risk_score": 2, "brief_cue": "secret-token"}])
def test_repair_once_and_account_separately(mock_client, triage, first):
    client, requests = mock_client(first, triage)
    result = invoke(client)
    assert result.request_count == 2 and result.parse_repaired and result.error_code is None
    assert [(row.attempt, row.input_tokens, row.output_tokens) for row in result.costs] == [(1, 10, 5), (2, 10, 5)]
    assert "secret-token" not in requests[-1]["messages"][-1]["content"]
    assert all(row.latency_ms >= 0 for row in result.costs)


def test_two_failures_return_empty_result(mock_client):
    client, requests = mock_client("nonsense", {"risk_score": 2})
    result = invoke(client)
    assert result.parsed is None and result.error_code == "schema_error"
    assert not result.parse_repaired and len(requests) == result.request_count == 2


@pytest.mark.parametrize(("frame", "error"), [(httpx.ReadTimeout, "timeout"), (httpx.ConnectError, "network_error"), (503, "http_error")])
def test_technical_error_never_retries(mock_client, frame, error):
    client, requests = mock_client(frame)
    result = invoke(client)
    assert result.parsed is None and result.error_code == error
    assert len(requests) == result.request_count == 1
    assert result.costs[0].input_tokens == result.costs[0].output_tokens == 0


@pytest.mark.parametrize("second_reason", ["stop", "length"])
def test_truncation_is_observed_before_parsing_and_costed_once(triage, second_reason):
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        reason = "length" if len(requests) == 1 else second_reason
        return httpx.Response(200, json={
            "choices": [{"finish_reason": reason,
                         "message": {"content": None if len(requests) == 1 else json.dumps(triage)}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 20,
                      "completion_tokens_details": {"reasoning_tokens": 15}},
        })

    result = invoke(LLMClient(Config(thinking_profile="A"), transport=httpx.MockTransport(respond)))
    assert len(requests) == result.request_count == 2
    assert all(request["enable_thinking"] is False for request in requests)
    assert [entry.finish_reason for entry in result.costs] == ["length", second_reason]
    assert [entry.reasoning_tokens for entry in result.costs] == [15, 15]
    assert sum(entry.cost_cny for entry in result.costs) == pytest.approx(0.00036)
    if second_reason == "stop":
        assert result.parsed is not None and result.parse_repaired
    else:
        assert result.parsed is None and result.error_code == "truncated_output"
