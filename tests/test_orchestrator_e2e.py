import asyncio

import httpx
import pytest

from app.config import ROOT
from app.pipeline.orchestrator import Orchestrator
from eval.runner import read_cases, read_labels


def test_cascade_short_circuit_and_override(case, mock_client, triage, judged):
    client, requests = mock_client(triage)
    trace = asyncio.run(Orchestrator(client, mode="cascade", ocr_cache={}).run_case(case))
    assert trace.decision.disposition == "L4" and trace.stage1.short_circuited and trace.stage2 is None
    assert trace.llm_request_count == len(requests) == 1 and trace.total_tokens == 15
    client, requests = mock_client(triage, judged)
    runner = Orchestrator(client, mode="cascade", routing_overrides={"l1_safe_cutoff": 0.08}, ocr_cache={})
    assert asyncio.run(runner.run_case(case)).llm_request_count == len(requests) == 2


@pytest.mark.parametrize("mode", ["cascade", "cascade_rag"])
def test_deep_judge_context_and_non_verbatim_snippets(case, mock_client, triage, judged, mode):
    first = dict(triage, candidate_domains=["bullying_abuse"])
    client, requests = mock_client(first, judged)
    runner = Orchestrator(client, mode=mode, ocr_cache={})
    trace = asyncio.run(runner.run_case(case))
    assert trace.decision.disposition == "L2" and trace.stage2.violation_status == "violation"
    assert judged["key_snippets"][0] not in case.text
    assert runner.boards[case.board_id] in requests[1]["messages"][0]["content"]
    assert "校园欺凌与定向辱骂" in requests[1]["messages"][0]["content"]
    assert "隐私侵害与开盒曝光" not in requests[1]["messages"][0]["content"]
    assert len(trace.stage2.retrieved_precedent_ids) == (3 if mode == "cascade_rag" else 0)
    assert all(key in requests[1]["messages"][0]["content"] for key in trace.stage2.retrieved_precedent_ids)
    assert ("precedent_id" in requests[1]["messages"][0]["content"]) == (mode == "cascade_rag")


def test_appeal_unsafe_flag_and_protective_ocr_force_deep_review(case, mock_client, triage, judged):
    for changes, first in [
        ({"is_appeal": True}, triage),
        ({}, dict(triage, is_likely_safe=False)),
        ({"text": "反诈提醒", "image_paths": ["assets/test.png"]}, triage),
    ]:
        client, requests = mock_client(first, judged)
        runner = Orchestrator(client, mode="cascade", ocr_cache={})
        runner.l0.cache["assets/test.png"] = {"status": "ok", "full_text": "私聊发我验证码"}
        trace = asyncio.run(runner.run_case(case.model_copy(update=changes)))
        assert not trace.stage1.short_circuited and trace.llm_request_count == 2
        assert trace.decision.disposition == "L2"
        assert "vulgar_harassment" in requests[1]["messages"][0]["content"]
        if "image_paths" in changes:
            assert trace.l0.emergency_suppressed_by_protective_cue and trace.l0.emergency_hit is None
            assert "图片OCR内容，非当前作者直接正文" in requests[0]["messages"][1]["content"]


@pytest.mark.parametrize("mode", ["baseline", "cascade"])
def test_missing_ocr_blocks_release_but_preserves_violation(case, mock_client, triage, judged, mode):
    case.image_paths = ["assets/missing.png"]
    for violation in (False, True):
        status = "violation" if violation else "not_violation"
        frames = ([dict(violation_status=status, disposition="L1" if violation else "L4", risk_domains=[], reasoning="示例")]
                  if mode == "baseline" else [triage, dict(judged, violation_status=status)])
        client, _ = mock_client(*frames)
        trace = asyncio.run(Orchestrator(client, mode=mode, ocr_cache={}).run_case(case))
        assert trace.l0.media_status == "ocr_failed" and trace.decision.review_required
        if violation:
            assert trace.decision.disposition == ("L1" if mode == "baseline" else "L2")
            assert trace.decision.review_reason == "media_ocr_incomplete"
        else:
            assert trace.decision.disposition is None and trace.decision.decision_status == "deferred"
            assert trace.decision.review_reason == "media_ocr_failed"


def test_baseline_provisional_l1_and_technical_failure(case, mock_client):
    client, requests = mock_client(dict(violation_status="violation", disposition="L1", risk_domains=[], reasoning="示例"))
    trace = asyncio.run(Orchestrator(client, mode="baseline", ocr_cache={}).run_case(case))
    assert trace.decision.decision_status == "provisional" and trace.decision.is_temporary
    assert trace.decision.review_reason == "pre_delete_hold" and trace.llm_request_count == 1
    assert "vulgar_harassment" in requests[0]["messages"][0]["content"]
    client, _ = mock_client(httpx.ConnectError)
    trace = asyncio.run(Orchestrator(client, mode="baseline", ocr_cache={}).run_case(case))
    assert trace.decision.disposition is None and trace.baseline_error == "network_error"


def test_batch_error_states_and_label_isolation(case, mock_client, triage, judged):
    client, _ = mock_client(httpx.ReadTimeout, judged, triage)
    runner = Orchestrator(client, mode="cascade", ocr_cache={})
    traces = asyncio.run(runner.run_batch([case, case.model_copy(update={"case_id": "second"})], concurrency=1))
    assert [trace.case_id for trace in traces] == [case.case_id, "second"]
    assert traces[0].stage1_error == "timeout" and traces[0].stage1 is None
    assert traces[0].decision.disposition == "L2"
    assert all("labels.jsonl" not in path.read_text(encoding="utf-8") for path in (ROOT / "app").rglob("*.py"))
    assert len(read_cases(set(read_labels()))) == 136
