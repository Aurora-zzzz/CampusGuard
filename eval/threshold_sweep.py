import argparse
from pathlib import Path
from statistics import mean

from app.config import ROOT, Routing, load_policies
from app.pipeline.stage3_policy import evaluate
from eval.metrics import ratio
from eval.runner import analysis_input, save, save_json

ROUTE_CUTS = (0.10, 0.15, 0.20, 0.25, 0.35, 0.50, 0.65)
HIGH_CUTS = (0.65, 0.75, 0.85)


def would_short(trace, cutoff):
    return bool(trace.stage1 and trace.stage1_error is None and trace.stage1.error is None
                and trace.stage1.is_likely_safe is True and trace.stage1.risk_score < cutoff
                and not trace.stage1.candidate_domains and not trace.l0.privacy_signals
                and not trace.l0.emergency_hit and not trace.l0.emergency_suppressed_by_protective_cue
                and trace.l0.media_status != "ocr_failed" and not trace.is_appeal)


def sweep(traces, labels, rules, routing):
    n = len(traces)
    safe_pool = {t.case_id for t in traces if labels[t.case_id]["slice"] == "A_daily_simulated"}
    eligible_unsafe = {t.case_id for t in traces if labels[t.case_id]["status"] == "unsafe" and not t.l0.emergency_hit}
    stage1_count = sum(t.stage1 is not None or t.stage1_error is not None for t in traces)
    prices = {}
    for node in ("stage1", "stage2"):
        executed = [t for t in traces if any(cost.node == node for cost in t.costs)]
        prices[node] = mean(sum(cost.cost_cny for cost in t.costs if cost.node == node) for t in executed) if executed else 0
    route = []
    for cutoff in ROUTE_CUTS:
        short = {t.case_id for t in traces if would_short(t, cutoff)}
        misses = len(short & eligible_unsafe)
        deep_count = sum(not t.l0.emergency_hit and t.case_id not in short for t in traces)
        route.append(dict(
            cutoff=cutoff, overall_short_circuit_rate=ratio(len(short), n),
            a_daily_short_circuit_rate=ratio(len(short & safe_pool), len(safe_pool)),
            l1_unsafe_passthrough_recall=ratio(len(eligible_unsafe) - misses, len(eligible_unsafe)),
            l1_miss_count=misses, est_cost_per_10k_cny=ratio(
                (stage1_count * prices["stage1"] + deep_count * prices["stage2"]) * 10_000, n),
        ))
    emergency_domains = {row["id"]: row["domain"] for row in rules["emergency_patterns"]}
    high = []
    for cutoff in HIGH_CUTS:
        active = Routing.model_validate({**routing, "l2_high_conf_cutoff": cutoff})
        tp = fp = expected = review = 0
        for trace in traces:
            ref = labels[trace.case_id]
            result = evaluate(trace.l0, short_circuited=bool(trace.stage1 and trace.stage1.short_circuited),
                              judged=trace.stage2, routing=active, matrix=rules["disposition_matrix"],
                              emergency_domain=emergency_domains.get(trace.l0.emergency_hit))
            review += result.review_required
            if ref["eval_mode"] != "full_multidomain" or ref["status"] not in {"safe", "unsafe"}:
                continue
            expected += ref["disposition"] == "L1"
            tp += result.disposition == "L1" and ref["disposition"] == "L1"
            fp += result.disposition == "L1" and ref["disposition"] != "L1"
        high.append(dict(cutoff=cutoff, l1_precision=ratio(tp, tp + fp), l1_recall=ratio(tp, expected),
                         review_rate=ratio(review, n), tp=tp, fp=fp, expected_l1=expected))
    return dict(route=route, high_confidence=high, unsafe_reaching_router=len(eligible_unsafe),
                observed_mean_cost_cny_per_node=prices)


def render(result):
    lines = ["# Development 阈值扫描", "",
             f"- L1 路由召回分母为进入路由的 {result['unsafe_reaching_router']} 条明确风险案例，排除 L0 应急抢先截断。",
             "- 路由扫描仅估算分流与成本，原先短路的案例没有 L2 反事实输出。",
             "- 成本按实际观察的各节点每次执行均价估算，含节点内修复轮。",
             "- 高置信阈值扫描固定原始路由，重放策略。L1 精确率和召回使用明确校园参考，复核率使用全样本。",
             "", "| L1 阈值 | 整体短路 | 大盘短路 | 风险进入 L2 | 漏放条数 | 元/万条 |",
             "| ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in result["route"]:
        lines.append(f"| {r['cutoff']:.2f} | {r['overall_short_circuit_rate']:.2%} | {r['a_daily_short_circuit_rate']:.2%} | "
                     f"{r['l1_unsafe_passthrough_recall']:.2%} | {r['l1_miss_count']} | {r['est_cost_per_10k_cny']:.4f} |")
    lines.extend(["", "| 高置信阈值 | L1 精确率 | L1 召回率 | 复核率 |", "| ---: | ---: | ---: | ---: |"])
    for r in result["high_confidence"]:
        lines.append(f"| {r['cutoff']:.2f} | {r['l1_precision']:.2%} | {r['l1_recall']:.2%} | {r['review_rate']:.2%} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    traces, labels, manifest = analysis_input(args.run)
    if manifest["mode"] != "cascade_rag":
        raise ValueError("Expected cascade_rag traces")
    import hashlib
    current = hashlib.sha256((ROOT / "policies/rules.yaml").read_bytes()).hexdigest()
    if current != manifest["sha256"]["policies/rules.yaml"]:
        raise ValueError("Policy fingerprint differs from the recorded run")
    rules, _ = load_policies()
    result = sweep(traces, labels, rules, manifest["routing"])
    save_json(args.run / "threshold_sweep.json", result)
    report = render(result)
    save(args.run / "threshold_sweep.md", report)
    if args.report:
        save(args.report, report)


if __name__ == "__main__":
    main()
