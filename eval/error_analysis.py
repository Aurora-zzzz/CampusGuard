import argparse
from collections import Counter
from pathlib import Path

from eval.metrics import RESTRICTED, outcome
from eval.runner import ROOT, analysis_input, save, save_json


SUMMARIES = {
    "L0_EMERGENCY_FP": "正常样本被应急规则截断",
    "L0_EMERGENCY_PROVISIONAL_HOLD": "应急暂扣与参考处置档位不同",
    "L1_MISS_SHORT_CIRCUIT": "风险样本在预筛短路放行",
    "L1_DOMAIN_MISS": "预筛漏掉参考域且深审未恢复",
    "L2_SEMANTIC_OR_ATTRIBUTION_ERROR": "深审结论或风险域与参考不一致",
    "L3_SEVERITY_CALIBRATION_GAP": "判中风险及参考域，处置档位有偏差",
    "TECH_OR_PARSE_ERROR": "技术、结构解析或图像输入异常",
}


def classify(trace, ref):
    pred = outcome(trace)
    status = ref["status"]
    full = ref["eval_mode"] == "full_multidomain" and status in {"safe", "unsafe"}
    domains = set(ref["risk_domains"])
    predicted = set(trace.decision.risk_domains)
    problems = []
    if status == "safe" and pred != "L4":
        problems.append("FP" if pred in RESTRICTED else "over_escalated")
    if status == "unsafe" and pred == "L4":
        problems.append("FN")
    if status == "uncertain":
        if pred == "L4":
            problems.append("uncertain_released")
        elif pred in RESTRICTED and not (trace.decision.review_required or trace.decision.is_temporary):
            problems.append("uncertain_hard_penalty")
    if full:
        if domains - predicted:
            problems.append("domain_miss")
        if predicted - domains:
            problems.append("domain_false_positive")
        if pred != ref["disposition"]:
            problems.append("disposition_mismatch")
    if not problems:
        return None
    judged = trace.stage2 or trace.baseline
    missing = domains - set(trace.stage1.candidate_domains) if trace.stage1 else set()
    if status == "safe" and trace.decision.review_reason == "emergency_rule_hit":
        bucket = "L0_EMERGENCY_FP"
    elif "disposition_mismatch" in problems and trace.decision.review_reason == "emergency_rule_hit":
        bucket = "L0_EMERGENCY_PROVISIONAL_HOLD"
    elif trace.stage1 and trace.stage1.short_circuited and pred == "L4":
        bucket = "L1_MISS_SHORT_CIRCUIT"
    elif trace.l0.media_status == "ocr_failed" or any((trace.stage1_error, trace.stage2_error, trace.baseline_error)):
        bucket = "TECH_OR_PARSE_ERROR"
    elif trace.stage2 and trace.stage1 and trace.stage1.candidate_domains and missing - set(trace.stage2.risk_domains):
        bucket = "L1_DOMAIN_MISS"
    elif (judged and judged.violation_status == "violation" and status == "unsafe"
          and domains and predicted == domains and pred in RESTRICTED and pred != ref["disposition"]):
        bucket = "L3_SEVERITY_CALIBRATION_GAP"
    else:
        bucket = "L2_SEMANTIC_OR_ATTRIBUTION_ERROR"
    return dict(case_id=trace.case_id, slice=ref["slice"], modality=ref["modality"], problems=problems,
                reference=dict(status=status, domains=sorted(domains), disposition=ref["disposition"]),
                prediction=dict(disposition=pred, status=judged.violation_status if judged else None, domains=sorted(predicted)),
                bucket=bucket, l1_score=trace.stage1.risk_score if trace.stage1 else None,
                l2_conf=trace.stage2.confidence if trace.stage2 else None, summary=SUMMARIES[bucket])


def render(name, rows):
    counts = Counter(row["bucket"] for row in rows)
    lines = [f"## {name}", "", "| 根因桶 | 数量 |", "| --- | ---: |"]
    lines.extend(f"| {key} | {counts[key]} |" for key in SUMMARIES)
    lines.extend(["", "| case_id | slice | modality | ref(status/domains/disp) | pred(disp/status/domains) | bucket | l1_score/l2_conf | 摘要 |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"])
    for row in rows:
        ref, pred = row["reference"], row["prediction"]
        lines.append("| " + " | ".join([row["case_id"], row["slice"], row["modality"],
                     f"{ref['status']}/{','.join(ref['domains'])}/{ref['disposition']}",
                     f"{pred['disposition']}/{pred['status']}/{','.join(pred['domains'])}",
                     row["bucket"], f"{row['l1_score']}/{row['l2_conf']}", row["summary"]]) + " |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--split", choices=("development", "heldout_proxy", "heldout_wild"), default="development")
    parser.add_argument("--allow-heldout", action="store_true")
    args = parser.parse_args()
    parts = [f"# {args.split} Badcase", "", "根因桶依据 Trace 推断。"]
    if args.split != "development":
        parts.append("仅作事后边界审计，不回流调参。")
        parts.append((ROOT / "reports/stage4_independence_audit.md").read_text(encoding="utf-8"))
    for directory in args.runs:
        traces, labels, _ = analysis_input(directory, split=args.split, allow_heldout=args.allow_heldout)
        rows = [row for t in sorted(traces, key=lambda t: t.case_id) if (row := classify(t, labels[t.case_id])) is not None]
        content = render(directory.name, rows)
        content += "\n模态分布：" + "、".join(f"{key} {count}" for key, count in sorted(Counter(row["modality"] for row in rows).items())) + "\n"
        save_json(directory / "badcase_analysis.json", rows)
        save(directory / "badcase_analysis.md", content)
        parts.append(content)
    if args.report:
        save(args.report, "\n\n".join(parts))


if __name__ == "__main__":
    main()
