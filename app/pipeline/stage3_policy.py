from app.config import Routing
from app.schemas import BaselineSingleResult, Disposition, L0Result, PolicyDecision, Stage2JudgeResult


def decision(level, status, rule, domains=(), *, temporary=False, reason=None):
    return PolicyDecision(
        disposition=level, decision_status=status, matched_policy_rule=rule,
        risk_domains=list(domains), is_temporary=temporary, review_required=reason is not None, review_reason=reason,
    )


def deferred(reason, domains=()):
    return decision(None, "deferred", reason, domains, reason=reason)


def media_guard(result: PolicyDecision, l0: L0Result, status: str) -> PolicyDecision:
    if l0.media_status != "ocr_failed":
        return result
    if result.disposition == Disposition.L4:
        return deferred("media_ocr_failed", result.risk_domains)
    if status == "violation" and result.disposition is not None:
        return result.model_copy(update={"review_required": True, "review_reason": "media_ocr_incomplete"})
    return result


def baseline_decision(l0: L0Result, result: BaselineSingleResult | None) -> PolicyDecision:
    if result is None or result.error is not None:
        return deferred("system_fallback")
    status, level, domains = result.violation_status, result.disposition, result.risk_domains
    if status == "undetermined" or level is None or level == "deferred":
        return deferred("manual_triage", domains)
    if (status == "not_violation") != (level == Disposition.L4):
        return deferred("system_fallback", domains)
    if level == Disposition.L1:
        output = decision(level, "provisional", "baseline_l1", domains, temporary=True, reason="pre_delete_hold")
    else:
        output = decision(level, "decided", "baseline", domains)
    return media_guard(output, l0, status)


def evaluate(
    l0: L0Result, *, short_circuited: bool, judged: Stage2JudgeResult | None, routing: Routing,
    matrix: dict, emergency_domain=None,
) -> PolicyDecision:
    if l0.emergency_hit and not l0.emergency_suppressed_by_protective_cue:
        return decision("L2", "provisional", l0.emergency_hit, [emergency_domain] if emergency_domain else [],
                        temporary=True, reason="emergency_rule_hit")
    if short_circuited and l0.media_status != "ocr_failed":
        return decision("L4", "decided", "stage1_safe_short_circuit")
    if judged is None or judged.error is not None:
        return deferred("system_fallback")
    status, severity, domains = judged.violation_status, judged.severity, judged.risk_domains
    if status == "violation":
        if judged.confidence < routing.l2_uncertain_cutoff:
            reason = "low_confidence_violation"
            output = decision("L2", "provisional", reason, domains, temporary=True, reason=reason)
        elif severity == "high" and judged.confidence < routing.l2_high_conf_cutoff:
            reason = "high_severity_medium_confidence"
            output = decision("L2", "provisional", reason, domains, temporary=True, reason=reason)
        elif severity == "none":
            output = decision("L3", "decided", "violation_none_severity_fallback", domains)
        else:
            spec = matrix["violation"][severity]
            temporary = spec["is_temporary"]
            output = decision(spec["disposition"], "provisional" if temporary else "decided",
                              f"violation_{severity}", domains, temporary=temporary, reason=spec.get("review_reason"))
    elif status == "not_violation":
        output = decision(matrix["not_violation"]["disposition"], "decided", "not_violation")
    elif severity in {"high", "medium"}:
        spec = matrix["undetermined"]["high_or_medium_risk"]
        output = decision(spec["disposition"], "provisional", "high_risk_uncertain", domains,
                          temporary=spec["is_temporary"], reason=spec["review_reason"])
    else:
        output = deferred(matrix["undetermined"]["low_risk"]["review_reason"], domains)
    return media_guard(output, l0, status)
