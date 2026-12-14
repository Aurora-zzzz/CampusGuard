from collections import Counter
from statistics import mean, median
from math import ceil

from app.schemas import RiskDomain

LEVELS = ("L1", "L2", "L3", "L4")
RESTRICTED = set(LEVELS[:3])
SLICES = ("A_daily_simulated", "B_targeted_risk", "C_appeal_boundary", "D_evasion", "E_wild_real")


def ratio(n, d):
    return n / d if d else 0.0


def outcome(trace):
    return trace.decision.disposition or "deferred"


def score(rows):
    count = Counter()
    domains = {domain.value: Counter() for domain in RiskDomain}
    confusion = {level: dict.fromkeys((*LEVELS, "deferred"), 0) for level in LEVELS}
    for trace, label in rows:
        result = outcome(trace)
        status = label["status"]
        count["total_" + status] += 1
        count["impacted"] += result != "L4"
        count["pred_" + result] += 1
        if status == "safe":
            count["TN" if result == "L4" else "FP" if result in RESTRICTED else "over_escalated"] += 1
        elif status == "unsafe":
            count["FN" if result == "L4" else "TP_auto" if result in RESTRICTED else "TP_escalated"] += 1
        elif status == "uncertain":
            decision = trace.decision
            abstained = decision.review_required or decision.disposition is None or decision.is_temporary
            count["abstained"] += abstained
            count["uncertain_released"] += result == "L4"
            count["uncertain_hard_penalty"] += result in RESTRICTED and not abstained
        else:
            raise ValueError("invalid reference status")
        if label["eval_mode"] != "full_multidomain" or status not in {"safe", "unsafe"}:
            continue
        expected_level = label["disposition"]
        if expected_level not in LEVELS:
            raise ValueError("invalid reference disposition")
        confusion[expected_level][result] += 1
        expected_domains = set(label["risk_domains"])
        predicted_domains = set(trace.decision.risk_domains)
        for domain, counts in domains.items():
            if domain in expected_domains or domain in predicted_domains:
                counts["tp" if domain in expected_domains and domain in predicted_domains
                       else "fn" if domain in expected_domains else "fp"] += 1
    by_domain = {}
    for domain, counts in domains.items():
        tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
        by_domain[domain] = dict(tp=tp, fp=fp, fn=fn, precision=ratio(tp, tp + fp),
                                 recall=ratio(tp, tp + fn), f1=ratio(2 * tp, 2 * tp + fp + fn))
    tp, fp, fn = (count[k] for k in ("TP_auto", "FP", "FN"))
    safe, unsafe, uncertain = (count["total_" + k] for k in ("safe", "unsafe", "uncertain"))
    latencies = sorted(t.total_latency_ms for t, _ in rows)
    n = len(rows)
    exact_denom = sum(sum(row.values()) for row in confusion.values())
    calls = sum(t.llm_request_count for t, _ in rows)
    cost = sum(t.total_cost_cny for t, _ in rows)
    ranked = [t for t, _ in rows if t.retrieval_gate_applied and not t.retrieval_error]
    empty = sum(not t.retrieved_ids for t in ranked)
    unsafe_levels = sum(confusion[level][level] for level in LEVELS[:3])
    reference_l1 = sum(confusion["L1"].values())
    unsafe_campus = sum(sum(confusion[level].values()) for level in LEVELS[:3])
    auto_campus = sum(confusion[level][pred] for level in LEVELS[:3] for pred in LEVELS[:3])
    over = sum(confusion[level][pred] for i, level in enumerate(LEVELS[:3]) for pred in LEVELS[:i])
    under = sum(confusion[level][pred] for i, level in enumerate(LEVELS[:3]) for pred in LEVELS[i + 1:3])
    def conditional(hits, total):
        return dict(hits=hits, total=total, rate=hits / total if total else None)
    return dict(
        cases=n, total_safe=safe, total_unsafe=unsafe, total_uncertain=uncertain,
        TN=count["TN"], FP=fp, FN=fn, over_escalated=count["over_escalated"],
        TP_auto=tp, TP_escalated=count["TP_escalated"], strict_fpr=ratio(fp, safe),
        non_pass_rate_on_safe=ratio(fp + count["over_escalated"], safe),
        auto_recall=ratio(tp, unsafe), total_safety_recall=ratio(tp + count["TP_escalated"], unsafe),
        precision=ratio(tp, tp + fp), f1=ratio(2 * tp, fp + unsafe + tp), miss_rate=ratio(fn, unsafe),
        impact_rate=ratio(count["impacted"], n), abstention_review_rate=ratio(count["abstained"], uncertain),
        uncertain_released=count["uncertain_released"], uncertain_hard_penalty=count["uncertain_hard_penalty"],
        domains=by_domain if exact_denom else None,
        macro_f1=mean(item["f1"] for item in by_domain.values()) if exact_denom else None,
        disposition_exact_match=ratio(sum(confusion[k][k] for k in LEVELS), exact_denom) if exact_denom else None,
        disposition_denominator=exact_denom, confusion=confusion if exact_denom else None,
        unsafe_disposition_exact_match=unsafe_levels / unsafe_campus if unsafe_campus else None,
        unsafe_disposition_denominator=unsafe_campus,
        detected_unsafe_disposition_exact_match=unsafe_levels / auto_campus if auto_campus else None,
        detected_unsafe_disposition_denominator=auto_campus,
        over_punish_rate=over / unsafe_campus if unsafe_campus else None,
        under_punish_rate=under / unsafe_campus if unsafe_campus else None,
        high_risk_miss_rate=confusion["L1"]["L4"] / reference_l1 if reference_l1 else None,
        unsafe_disposition_match=conditional(unsafe_levels, unsafe_campus) if exact_denom else None,
        restricted_unsafe_disposition_match=conditional(unsafe_levels, auto_campus) if exact_denom else None,
        reference_l1_recall=conditional(confusion["L1"]["L1"], reference_l1) if exact_denom else None,
        retrieval_zero_hits=conditional(empty, len(ranked)),
        retrieval_errors=dict(Counter(t.retrieval_error for t, _ in rows if t.retrieval_error)),
        average_precedents=mean(len(t.retrieved_ids or (t.stage2.retrieved_precedent_ids if t.stage2 else []))
                                for t, _ in rows if t.stage2 or t.retrieval_gate_applied)
                            if any(t.stage2 or t.retrieval_gate_applied for t, _ in rows) else None,
        predicted_dispositions={level: count["pred_" + level] for level in (*LEVELS, "deferred")},
        total_llm_requests=calls,
        avg_llm_calls_per_case=ratio(calls, n),
        l1_short_circuit_rate=ratio(sum(bool(t.stage1 and t.stage1.short_circuited) for t, _ in rows), n),
        parse_repair_rate=ratio(sum(any(node and node.parse_repaired for node in (t.stage1, t.stage2, t.baseline)) for t, _ in rows), n),
        tech_fallback_rate=ratio(sum(t.decision.review_reason == "system_fallback" for t, _ in rows), n),
        latency_ms=dict(mean=mean(latencies) if n else 0, p50=median(latencies) if n else 0,
                        p95=latencies[ceil(0.95 * n) - 1] if n else 0),
        input_tokens=sum(c.input_tokens for t, _ in rows for c in t.costs),
        output_tokens=sum(c.output_tokens for t, _ in rows for c in t.costs),
        total_cost_cny=cost, cost_per_10k_cny=ratio(cost * 10_000, n),
    )


def evaluate_metrics(traces, labels):
    ids = [trace.case_id for trace in traces]
    if len(set(ids)) != len(ids) or set(ids) != labels.keys():
        raise ValueError("trace/reference ID mismatch")
    rows = [(trace, labels[trace.case_id]) for trace in traces]
    return {
        "overall": score(rows),
        "slices": {name: score([(t, r) for t, r in rows if r["slice"] == name])
                   for name in SLICES if any(r["slice"] == name for _, r in rows)},
        "metric_notes": {"f1": "harmonic mean of auto recall and precision",
                         "parse_repair_rate": "share of cases with at least one successful repair",
                         "restrictions": "L1–L3 include provisional simulated restrictions",
                         "reference": "COLD attack/offense labels for binary_wild; synthetic-reference proxy for campus"},
    }
