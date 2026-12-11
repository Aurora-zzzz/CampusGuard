import json
import socket

import httpx
import pytest

from app.config import Config
from app.llm_client import LLMClient
from app.schemas import CaseInput


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Real HTTP transport is forbidden in offline tests")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", blocked)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", blocked)
    for method in ("connect", "connect_ex"):
        original = getattr(socket.socket, method)

        def guarded(sock, address, original=original):
            # Windows asyncio uses a loopback socket pair for its wakeup pipe.
            if isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}:
                return original(sock, address)
            return blocked(sock, address)

        monkeypatch.setattr(socket.socket, method, guarded)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


@pytest.fixture
def mock_client():
    def factory(*frames):
        requests = []

        def respond(request):
            index = len(requests)
            requests.append(json.loads(request.content))
            frame = frames[index]
            if isinstance(frame, type) and issubclass(frame, httpx.RequestError):
                raise frame("offline failure", request=request)
            if isinstance(frame, int):
                return httpx.Response(frame)
            content = json.dumps(frame, ensure_ascii=False) if isinstance(frame, dict) else frame
            return httpx.Response(200, json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            })

        return LLMClient(Config(), transport=httpx.MockTransport(respond)), requests
    return factory


@pytest.fixture
def case():
    return CaseInput(case_id="TEST-001", text="今天的课程安排", messages=[], image_paths=[],
                     board_id="campus_forum_demo", is_appeal=False)


@pytest.fixture
def triage():
    return {"is_likely_safe": True, "risk_score": 0.08, "candidate_domains": [], "brief_cue": "正常"}


@pytest.fixture
def judged():
    return {
        "reasoning": "示例内容有定向攻击", "violation_status": "violation",
        "risk_domains": ["bullying_abuse"], "severity": "medium", "confidence": 0.9,
        "attribution": "current_author", "evasion_signals": [], "key_snippets": ["仅为展示"],
        "missing_critical_info": [],
    }
