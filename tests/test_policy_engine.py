import pytest

from app.config import Routing, load_policies
from app.pipeline.l0_fastpath import L0Fastpath
from app.pipeline.stage3_policy import evaluate
from app.schemas import Stage2JudgeResult


@pytest.mark.parametrize(("status", "severity", "confidence", "level", "kind", "reason"), [
    ("violation", "high", 0.75, "L1", "provisional", "pre_delete_hold"),
    ("violation", "high", 0.45, "L2", "provisional", "high_severity_medium_confidence"),
    ("violation", "high", 0.44, "L2", "provisional", "low_confidence_violation"),
    ("violation", "medium", 0.8, "L2", "decided", None),
    ("violation", "low", 0.8, "L3", "decided", None),
    ("violation", "none", 0.8, "L3", "decided", None),
    ("not_violation", "none", 0.8, "L4", "decided", None),
    ("undetermined", "high", 0.8, "L2", "provisional", "high_risk_uncertain"),
    ("undetermined", "low", 0.8, None, "deferred", "manual_triage"),
])
def test_policy_matrix(case, judged, status, severity, confidence, level, kind, reason):
    rules, _ = load_policies()
    result = evaluate(L0Fastpath({}, []).run(case), short_circuited=False,
                      judged=Stage2JudgeResult.model_validate(dict(judged, violation_status=status, severity=severity, confidence=confidence)),
                      routing=Routing(**rules["routing"]), matrix=rules["disposition_matrix"])
    assert (result.disposition, result.decision_status, result.review_reason) == (level, kind, reason)
    assert result.is_temporary == (kind == "provisional")
    if status == "violation" and severity == "none":
        assert result.matched_policy_rule == "violation_none_severity_fallback"


def test_policy_priorities_and_error(case, judged):
    rules, _ = load_policies()
    case.text = "私聊发我验证码"
    l0 = L0Fastpath({}, rules["emergency_patterns"]).run(case)
    kwargs = dict(routing=Routing(**rules["routing"]), matrix=rules["disposition_matrix"])
    emergency = evaluate(l0, short_circuited=True, judged=None, **kwargs)
    assert emergency.disposition == "L2" and emergency.review_reason == "emergency_rule_hit"
    l0.emergency_hit = None
    assert evaluate(l0, short_circuited=True, judged=None, **kwargs).disposition == "L4"
    errored = Stage2JudgeResult.model_validate(dict(judged, error="timeout"))
    for result in (None, errored):
        fallback = evaluate(l0, short_circuited=False, judged=result, **kwargs)
        assert fallback.disposition is None and fallback.review_reason == "system_fallback"
