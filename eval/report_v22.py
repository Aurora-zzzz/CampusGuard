import argparse
from collections import Counter
from pathlib import Path

from eval.error_analysis import classify
from eval.metrics import RESTRICTED, evaluate_metrics, outcome
from eval.runner import ROOT, analysis_input, save, save_json


def category(trace):
    value = outcome(trace)
    return "restricted" if value in RESTRICTED else str(value)


def percentage(value, denominator=None):
    if value is None:
        return "N/A"
    if denominator:
        return f"{value:.2%} ({round(value * denominator)}/{denominator})"
    return f"{value:.2%}"


def count_metric(data):
    return percentage(data["rate"], data["total"]) if data else "N/A"


def cells(overall, manifest):
    return [
        percentage(overall["auto_recall"], overall["total_unsafe"]),
        percentage(overall["total_safety_recall"], overall["total_unsafe"]),
        percentage(overall["strict_fpr"], overall["total_safe"]),
        percentage(overall["f1"]),
        percentage(overall["disposition_exact_match"], overall["disposition_denominator"]),
        count_metric(overall["unsafe_disposition_match"]),
        count_metric(overall["restricted_unsafe_disposition_match"]),
        percentage(overall["over_punish_rate"], overall["unsafe_disposition_denominator"]),
        percentage(overall["under_punish_rate"], overall["unsafe_disposition_denominator"]),
        percentage(overall["high_risk_miss_rate"], (overall["reference_l1_recall"] or {}).get("total")),
        count_metric(overall["reference_l1_recall"]),
        percentage(overall["macro_f1"]),
        str(overall["uncertain_released"]),
        count_metric(overall["retrieval_zero_hits"]),
        f"{overall['average_precedents']:.2f}" if overall["average_precedents"] is not None else "N/A",
        str(manifest["usage"]["requests"]),
        f"¥{manifest['usage']['cost_cny']:.6f}",
    ]


def report(history, current):
    names = ["历史 RAG Off", "历史 V2.1 Sparse", "V2.2 Sparse+Gate", "V2.2 Dense+Gate", "V2.2 Hybrid+Gate"]
    labels = ["自动限制召回", "含待审安全召回", "严格误伤率", "F1", "总档位一致率", "违规档位一致率",
              "已限制违规档位一致率", "过罚率", "轻罚率", "高危漏放率", "参考 L1 精确档位召回",
              "四域 Macro-F1", "未决错放数", "门控 0 命中回退率", "每条深审平均判例数",
              "实付 LLM 请求数", "LLM 估算费用"]
    lines = ["# V2.2 共享 L1 检索机制复测", "",
             "本轮为阶段 4 后的定向机制复测。前两列为阶段 4 历史参照，后三列为同批次受控对照。",
             "校园代理回归集曾有 74 个历史 ID，V2 调参阶段保留。COLD 使用原始二分类攻击或冒犯标签，其首次零暴露记录见阶段 4 审计。",
             "COLD 四域分类和处置档位指标为 N/A (binary_wild)。", ""]
    results = {}
    for kind, split in (("proxy", "heldout_proxy"), ("wild", "heldout_wild")):
        paths = [history / f"{split}_cascade_rag_off", history / f"{split}_cascade_rag",
                 *(current / f"v2_2_{kind}_{mode}_gated" for mode in ("sparse", "dense", "hybrid"))]
        runs = [analysis_input(path, split=split, allow_heldout=True) for path in paths]
        keys = [set(r[1]) for r in runs]
        if any(key != keys[0] for key in keys[1:]):
            raise ValueError("Paired evaluation requires the exact same cases")
        results[split] = dict(comparisons={}, migrations=[])
        columns = []
        lines.extend([f"## {split}", "", "| 指标 | " + " | ".join(names) + " |",
                      "| --- | " + " | ".join(["---:"] * 5) + " |"])
        for name, (traces, refs, manifest) in zip(names, runs, strict=True):
            overall = evaluate_metrics(traces, refs)["overall"]
            buckets = Counter(item["bucket"] for t in traces if (item := classify(t, refs[t.case_id])))
            results[split]["comparisons"][name] = dict(metrics=overall, buckets=buckets,
                usage=manifest["usage"], embedding=manifest.get("embedding_usage"),
                truncations=manifest.get("new_llm_truncated"), commit=manifest["git_commit"])
            columns.append(cells(overall, manifest))
        for label, row in zip(labels, zip(*columns, strict=True), strict=True):
            lines.append(f"| {label} | " + " | ".join(row) + " |")
        lines.extend(["", "### 同批次迁移", ""])
        trace_maps = [{t.case_id: category(t) for t in run[0]} for run in runs[2:]]
        for left, right in ((0, 1), (0, 2), (1, 2)):
            changes = Counter((trace_maps[left][key], trace_maps[right][key]) for key in keys[0])
            lines.append(f"- {names[left + 2]} → {names[right + 2]}　"
                         + "，".join(f"{a}→{b} {n}" for (a, b), n in sorted(changes.items())))
            results[split]["migrations"].append(dict(before=names[left + 2], after=names[right + 2],
                changes=[dict(case_id=key, from_state=trace_maps[left][key], to_state=trace_maps[right][key])
                         for key in sorted(keys[0]) if trace_maps[left][key] != trace_maps[right][key]]))
        lines.extend(["", "### 归因与运行消耗", ""])
        for name, row in results[split]["comparisons"].items():
            lines.append(f"- {name}　归因 {dict(row['buckets'])}，Embedding {row['embedding']}，LLM 截断 {row['truncations']}。")
        lines.append("")
    path = ROOT / "reports/stage5_v2_2_hybrid_rag_ablation"
    save(path.with_suffix(".md"), "\n".join(lines))
    save_json(path.with_suffix(".json"), results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--current", type=Path, required=True)
    args = parser.parse_args()
    report(args.history, args.current)
