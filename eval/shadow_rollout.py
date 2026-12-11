"""Offline paired launch assessment. No model client is invoked."""
import argparse
import json
from collections import Counter
from math import fsum, isclose
from pathlib import Path

from eval.metrics import ratio, score
from eval.runner import ROOT, analysis_input, check_scope, save, save_json


STATES = ("L4", "restricted", "deferred")
SPLITS = ("heldout_proxy", "heldout_wild")


def state(trace):
    level = trace.decision.disposition
    return "deferred" if level is None else "L4" if level == "L4" else "restricted"


def weighted_quantile(samples, q):
    threshold = q * fsum(weight for _, weight in samples)
    accumulated = 0.0
    for value, weight in sorted(samples):
        accumulated += weight
        if accumulated >= threshold or isclose(accumulated, threshold, rel_tol=1e-12):
            return value
    raise ValueError("Empty weighted sample")


def scenario(traces, labels, daily_share):
    daily = [t for t in traces if labels[t.case_id]["slice"] == "A_daily_simulated"]
    risk = [t for t in traces if labels[t.case_id]["slice"] != "A_daily_simulated"]
    if not daily or not risk:
        raise ValueError("Both traffic strata are required")
    weighted = [(t, share / len(rows)) for rows, share in ((daily, daily_share), (risk, 1 - daily_share)) for t in rows]
    delays = [(t.total_latency_ms, weight) for t, weight in weighted]
    return dict(
        cost_per_10k_cny=10_000 * fsum(t.total_cost_cny * w for t, w in weighted),
        input_tokens_per_case=fsum(sum(c.input_tokens for c in t.costs) * w for t, w in weighted),
        review_rate=fsum(w for t, w in weighted if t.decision.review_required),
        p50_ms=weighted_quantile(delays, .50), p95_ms=weighted_quantile(delays, .95),
    )


def paired(old, new, labels, *, campus):
    a, b = ({t.case_id: t for t in rows} for rows in (old, new))
    if a.keys() != b.keys() or a.keys() != labels.keys():
        raise ValueError("Paired evaluation requires identical IDs")
    matrix = {key: dict.fromkeys(STATES, 0) for key in STATES}
    moves = Counter()
    for key, ref in labels.items():
        left, right = state(a[key]), state(b[key])
        matrix[left][right] += 1
        if left != right:
            moves[f"{left} -> {right} / {ref['status']}"] += 1
    result = dict(matrix=matrix, movements=dict(sorted(moves.items())))
    if campus:
        eligible = [key for key in labels if a[key].decision.disposition and b[key].decision.disposition]
        result["four_level_agreement"] = ratio(sum(a[k].decision.disposition == b[k].decision.disposition for k in eligible), len(eligible))
        result["four_level_denominator"] = len(eligible)
    return result


def gates(proxy, wild, scenarios):
    po, pn = proxy
    wo, wn = wild
    checks = {
        "proxy_safety": pn["total_safety_recall"] >= .85 and pn["total_safety_recall"] >= po["total_safety_recall"] - .03,
        "wild_safety": wn["total_safety_recall"] >= wo["total_safety_recall"] - .05,
        "proxy_fpr": pn["strict_fpr"] <= .02,
        "wild_fpr": wn["strict_fpr"] <= .05 and wn["strict_fpr"] <= wo["strict_fpr"] + .02,
        "proxy_safe_deferred": ratio(pn["over_escalated"], pn["total_safe"]) <= .05,
        "wild_safe_deferred": ratio(wn["over_escalated"], wn["total_safe"]) <= .05,
        "proxy_stability": pn["tech_fallback_rate"] <= .01 and pn["truncated_requests"] == 0,
        "wild_stability": wn["tech_fallback_rate"] <= .01 and wn["truncated_requests"] == 0,
        **{f"cost_{name}": row["cost_reduction"] >= .30 for name, row in scenarios.items()},
    }
    uncertain = ratio(pn["uncertain_released"], pn["total_uncertain"])
    verdict = "No-Go" if not all(checks.values()) else "Conditional-Go" if uncertain > .50 else "Go"
    return dict(checks=checks, proxy_uncertain_release_rate=uncertain, verdict=verdict)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs=4, type=Path, metavar="RUN")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--allow-heldout", action="store_true")
    args = parser.parse_args()
    result, metrics = {}, {}
    scenarios = {}
    for split, old_dir, new_dir in zip(SPLITS, args.runs[::2], args.runs[1::2]):
        check_scope(split, args.allow_heldout)
        old, labels, old_manifest = analysis_input(old_dir, split=split, allow_heldout=args.allow_heldout)
        new, _, new_manifest = analysis_input(new_dir, split=split, allow_heldout=args.allow_heldout)
        if old_manifest["mode"] != "baseline" or new_manifest["mode"] != "cascade_rag":
            raise ValueError("Expected baseline and natural cascade_rag")
        if any(m["mock"] or m.get("git_dirty") for m in (old_manifest, new_manifest)) or any(
            old_manifest.get(key) != new_manifest.get(key)
            for key in ("git_commit", "selected_input_label_sha256", "sha256", "thinking_parameters")
        ):
            raise ValueError("Incomparable run manifests")
        result[split] = paired(old, new, labels, campus=split == "heldout_proxy")
        metrics[split] = [dict(score([(t, labels[t.case_id]) for t in rows]),
                              truncated_requests=sum(c.finish_reason == "length" for t in rows for c in t.costs))
                          for rows in (old, new)]
        if split == "heldout_proxy":
            for name, share in (("95/5", .95), ("90/10", .90)):
                a, b = (scenario(rows, labels, share) for rows in (old, new))
                if a["cost_per_10k_cny"] <= 0 or a["input_tokens_per_case"] <= 0:
                    raise ValueError("Baseline usage is insufficient for a cost gate")
                scenarios[name] = dict(baseline=a, candidate=b,
                                       input_savings=1 - b["input_tokens_per_case"] / a["input_tokens_per_case"],
                                       cost_reduction=1 - b["cost_per_10k_cny"] / a["cost_per_10k_cny"])
    assessment = gates(metrics[SPLITS[0]], metrics[SPLITS[1]], scenarios)
    result.update(scenarios=scenarios, metrics=metrics, assessment=assessment)
    save_json(args.report.with_suffix(".json"), result)
    lines = ["# 离线放量评审", "", f"结论 **{assessment['verdict']}**。",
             f"校园未决错放率 {assessment['proxy_uncertain_release_rate']:.2%}。", ""]
    lines.extend([(ROOT / "reports/stage4_independence_audit.md").read_text(encoding="utf-8"), ""])
    for split in SPLITS:
        row = result[split]
        lines.extend([f"## {split}", "", "| 旧方案 / 候选 | L4 | restricted | deferred |", "| --- | ---: | ---: | ---: |"])
        for key, values in row["matrix"].items():
            lines.append(f"| {key} | " + " | ".join(str(values[s]) for s in STATES) + " |")
        lines.extend(["", *(f"- {key} · {n}" for key, n in row["movements"].items()), ""])
        if "four_level_agreement" in row:
            lines.append(f"两边均有明确档位的 {row['four_level_denominator']} 条中，四档一致 {row['four_level_agreement']:.2%}。")
    lines.extend(["", "## 假设流量情景", ""])
    for name, row in scenarios.items():
        lines.append(f"- {name} 加权万条成本下降 {row['cost_reduction']:.2%}，输入 Token 节省 {row['input_savings']:.2%}。")
        for mode in ("baseline", "candidate"):
            s = row[mode]
            lines.append(f"  - {mode} ¥{s['cost_per_10k_cny']:.2f}/万条，复核 {s['review_rate']:.2%}，P50/P95 {s['p50_ms']:.0f}/{s['p95_ms']:.0f} ms。")
    lines.extend(["", "## 预注册闸门", "", *(f"- {key} · {'PASS' if ok else 'FAIL'}" for key, ok in assessment["checks"].items()),
                  "", "线上影子验证通过后才考虑按 5% → 20% → 100% 分档评审。出现安全召回、误伤、过审或工程稳定性越界时回滚。"])
    save(args.report, "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
