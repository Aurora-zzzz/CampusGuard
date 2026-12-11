import argparse
import json
from pathlib import Path

from eval.metrics import LEVELS, SLICES
from eval.runner import MODES, ROOT, SPLITS, check_scope, save

FIELDS = (
    "cases", "total_safe", "total_unsafe", "total_uncertain", "TP_auto", "TP_escalated", "FP", "FN",
    "over_escalated", "precision", "auto_recall", "total_safety_recall", "f1", "miss_rate", "strict_fpr",
    "non_pass_rate_on_safe", "impact_rate", "l1_short_circuit_rate", "abstention_review_rate",
    "uncertain_released", "uncertain_hard_penalty", "macro_f1", "disposition_exact_match",
    "disposition_denominator", "total_llm_requests", "avg_llm_calls_per_case", "parse_repair_rate",
    "tech_fallback_rate", "input_tokens", "output_tokens", "total_cost_cny", "cost_per_10k_cny",
    "latency_ms.mean", "latency_ms.p50", "latency_ms.p95",
)


def value(row, key):
    for part in key.split("."):
        row = row[part]
    return f"{row:.6g}" if isinstance(row, float) else "N/A" if row is None else str(row)


def compare(directories, *, split="development", columns=("V0 Baseline", "V1 Cascade", "V2 Cascade RAG"), allow_heldout=False):
    check_scope(split, allow_heldout)
    manifests, metrics = [], []
    for mode, path in zip(MODES, directories, strict=True):
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
        if (manifest["mode"], manifest["split"], manifest["status"], manifest["mock"]) != (mode, split, "completed", False):
            raise ValueError("Expected completed real runs from the requested split in baseline/cascade/cascade_rag order")
        manifests.append(manifest)
        metrics.append(json.loads((path / "metrics.json").read_text(encoding="utf-8")))
    keys = ("selection", "model", "endpoint_sha256", "git_commit", "selected_input_label_sha256", "sha256", "routing",
            "input_cny_per_million", "output_cny_per_million", "timeout_s", "thinking_parameters", "node_max_tokens")
    if not manifests[0]["selection"] or any(
        any(other.get(k) != manifests[0].get(k) for k in keys) for other in manifests[1:]
    ):
        raise ValueError("Runs do not share the same evaluation configuration")
    reference = "COLD 二分类攻击/冒犯标签" if split == "heldout_wild" else "校园合成参考代理指标"
    lines = [f"# CampusGuard 三模式评测 · {split}", "",
             f"模型 {manifests[0]['model']}，{len(manifests[0]['selection'])} 条，{reference}。", ""]
    if split != "development":
        lines.extend([(ROOT / "reports/stage4_independence_audit.md").read_text(encoding="utf-8"), ""])
        lines.append("共享 L1 的流水线指标含复用的 L1 开销。实际新增请求以各 manifest 的 usage 为准。")
    for name in ("overall", *SLICES):
        rows = [m["overall"] if name == "overall" else m["slices"].get(name) for m in metrics]
        if not all(rows):
            continue
        lines.extend([f"## {name}", "", "| 指标 | " + " | ".join(columns) + " |",
                      "| --- | ---: | ---: | ---: |"])
        for field in FIELDS:
            lines.append("| " + " | ".join([field, *(value(row, field) for row in rows)]) + " |")
        for domain in rows[0]["domains"] or {}:
            lines.append("| " + " | ".join([domain + " F1", *(value(row["domains"][domain], "f1") for row in rows)]) + " |")
        for level in (*LEVELS, "deferred"):
            if all("predicted_dispositions" in row for row in rows):
                lines.append("| " + " | ".join([f"预测 {level}", *(value(row, f"predicted_dispositions.{level}") for row in rows)]) + " |")
        if split == "heldout_wild":
            lines.extend(["", "四域 F1 与档位一致率均为 N/A (binary_wild)。"])
        lines.append("")
    for mode, row in zip(columns, metrics):
        if row["overall"]["confusion"] is None:
            continue
        lines.extend([f"## {mode} 混淆矩阵", "", "| Reference ↓ / Predicted → | L1 | L2 | L3 | L4 | deferred |",
                      "| --- | ---: | ---: | ---: | ---: | ---: |"])
        for level in LEVELS:
            counts = row["overall"]["confusion"][level]
            lines.append("| " + " | ".join([level, *(str(counts[key]) for key in (*LEVELS, "deferred"))]) + " |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs=3, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--split", choices=SPLITS, default="development")
    parser.add_argument("--allow-heldout", action="store_true")
    parser.add_argument("--columns", nargs=3, default=("V0 Baseline", "V1 Cascade", "V2 Cascade RAG"))
    args = parser.parse_args()
    save(args.report, compare(args.runs, split=args.split, columns=args.columns, allow_heldout=args.allow_heldout))


if __name__ == "__main__":
    main()
