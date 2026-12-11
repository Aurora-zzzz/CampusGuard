"""Compare frozen V2.0 traces with the one final V2.1 development run."""
import json
from collections import Counter
from pathlib import Path

from app.config import ROOT
from eval.compare_runs import FIELDS, value
from eval.error_analysis import SUMMARIES, classify
from eval.metrics import LEVELS, SLICES
from eval.runner import analysis_input, save


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    names = ("dev_v1_baseline", "dev_v1_cascade", "dev_v1_cascade_rag", "dev_v2_cascade_rag")
    directories = [ROOT / "runs" / name for name in names]
    old, labels, previous = analysis_input(directories[2])
    new, _, final = analysis_input(directories[3])
    if previous["selection"] != final["selection"] or len(new) != 136 or final["mock"]:
        raise ValueError("Expected the same 136 real development cases")
    work = ROOT / "runs/stage3_6"
    results = {k: load(work / k / "result.json") for k in ("threshold", "l1", "l2")}
    metrics = [load(directory / "metrics.json") for directory in directories]
    lines = ["# CampusGuard Development V2.0 → V2.1", "",
             "相同 136 条开发集，校园合成参考代理指标。小批次用于选型。", "",
             "## 单变量验证", "", "| 实验 | 采纳 | 漏放前→后 | 未决放行前→后 | 正常误伤前→后 | 正常转审前→后 |",
             "| --- | --- | ---: | ---: | ---: | ---: |"]
    for key, row in results.items():
        changes = [f"{row['before'][field]} → {row['after'][field]}" for field in ("FN", "uncertain_released", "FP", "over_escalated")]
        lines.append("| " + " | ".join([key, "是" if row["adopted"] else "否", *changes]) + " |")
    old_index = {t.case_id: t for t in old}
    newly_deep = [t for t in new if t.stage2 and old_index[t.case_id].stage2 is None]
    recovered = [t.case_id for t in new if labels[t.case_id]["status"] == "unsafe"
                 and old_index[t.case_id].decision.disposition == "L4"
                 and t.decision.disposition in {"L1", "L2", "L3"}]
    lost = [t.case_id for t in new if labels[t.case_id]["status"] == "unsafe"
            and old_index[t.case_id].decision.disposition in {"L1", "L2", "L3"} and t.decision.disposition == "L4"]
    tuned = results["threshold"]
    added = tuned["after"]["cases"]
    lines.extend([
        "", "## 分开计算三项收益", "",
        f"- 纯阈值实验额外深审 {added} 条。明确风险挽回 {tuned['before']['FN'] - tuned['after']['FN']} 条。",
        f"- 最终自然路由深审完成数 {sum(t.stage2 is not None for t in old)} → {sum(t.stage2 is not None for t in new)}，其中 {len(newly_deep)} 条原先没有完成深审。",
        f"- 最终明确风险由 L4 转为限制等级 {len(recovered)} 条，原本限制后转为 L4 {len(lost)} 条。",
        "- 最终档位变化是组合配置的一次复测，独立 Prompt 贡献以小批次表为准。",
        "- L2 小批次固定 L1 候选域和判例检索，并强制深审，用于条件对比。",
        "- 判例库和严重度矩阵冻结。各批明细见 runs/stage3_6 下的 plan.json 与 result.json。",
    ])
    for name in ("overall", *SLICES):
        rows = [m["overall"] if name == "overall" else m["slices"].get(name) for m in metrics]
        if not all(rows):
            continue
        lines.extend(["", f"## {name}", "", "| 指标 | V0 Baseline | V1 Cascade | V2.0 Cascade RAG | V2.1 Tuned |",
                      "| --- | ---: | ---: | ---: | ---: |"])
        for field in FIELDS:
            lines.append("| " + " | ".join([field, *(value(row, field) for row in rows)]) + " |")
        for domain in rows[0]["domains"]:
            lines.append("| " + " | ".join([domain + " F1", *(value(row["domains"][domain], "f1") for row in rows)]) + " |")
    for name, metric in zip(names, metrics):
        lines.extend(["", f"## {name} 混淆矩阵", "",
                      "| 参考 / 预测 | L1 | L2 | L3 | L4 | deferred |",
                      "| --- | ---: | ---: | ---: | ---: | ---: |"])
        for level in LEVELS:
            row = metric["overall"]["confusion"][level]
            lines.append("| " + " | ".join([level, *(str(row[k]) for k in (*LEVELS, "deferred"))]) + " |")
    buckets = [Counter(row["bucket"] for t in items if (row := classify(t, labels[t.case_id])))
               for items in (old, new)]
    lines.extend(["", "## 六桶前后变化", "", "| 桶 | V2.0 | V2.1 |", "| --- | ---: | ---: |"])
    lines.extend(f"| {key} | {buckets[0][key]} | {buckets[1][key]} |" for key in SUMMARIES)
    save(ROOT / "reports/stage3_dev_iteration_v1_to_v2.md", "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
