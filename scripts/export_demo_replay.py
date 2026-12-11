"""Create the public allowlisted replay bundle from existing server results."""
import argparse
import json
from pathlib import Path

from app.config import ROOT
from app.web.view_models import project
from eval.runner import read_cases, read_labels, save_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    rows, index = [], {}
    proxy, wild = "heldout_proxy_cascade_rag", "heldout_wild_cascade_rag"
    batches = (proxy, wild, "heldout_proxy_cascade_rag_off", "heldout_proxy_baseline",
               "heldout_wild_baseline", "heldout_wild_cascade_rag_off")
    selectors = [
        (proxy, lambda t,m: bool(t["l0"]["emergency_hit"]), "应急规则生效，暂扣并要求复核。"),
        (proxy, lambda t,m: m["slice"] == "A_daily_simulated" and bool((t["stage1"] or {}).get("short_circuited")), "日常样本低分且无阻断，预筛直接放行。"),
        (proxy, lambda t,m: t["decision"]["review_reason"] == "pre_delete_hold", "深审判为高严重度，模拟预删暂扣。"),
        (proxy, lambda t,m: t["decision"]["disposition"] == "L2" and t["decision"]["decision_status"] == "decided", "深审后输出常规模拟限制。"),
        (proxy, lambda t,m: t["decision"]["disposition"] == "L3", "深审后输出较轻模拟限制。"),
        (wild, lambda t,m: t["decision"]["disposition"] is None, "COLD 样本进入待审，使用二分类参考。"),
        (proxy, lambda t,m: m["modality"] == "image_only" and t["stage2"] is not None, "纯图走 OCR 文本路径，视觉位置和作者归属需单独核验。"),
        (proxy, lambda t,m: m["modality"] == "text_image" and t["stage2"] is not None, "正文与图片 OCR 共同进入深审。"),
        (wild, lambda t,m: t["decision"]["disposition"] in {"L1","L2","L3"}, "域外文本触发限制，用于观察迁移表现。"),
        ("heldout_proxy_baseline", lambda t,m: m["status"] == "uncertain" and t["decision"]["disposition"] is None, "冻结参考为未决，历史基线也输出待审。"),
    ]
    for batch in batches:
        directory = root / "runs" / batch
        manifest = json.loads((directory/"manifest.json").read_text(encoding="utf-8"))
        traces = [json.loads(line) for line in (directory/"traces.jsonl").read_text(encoding="utf-8").splitlines()]
        ids = {t["case_id"] for t in traces}
        labels = read_labels(manifest["split"], ids=ids, root=root, allow_heldout=True)
        cases = {c.case_id:c.model_dump(mode="json") for c in read_cases(ids, root=root)}
        from eval.error_analysis import classify
        from app.schemas import PipelineTrace
        index[batch] = {}
        for item in traces:
            key = item["case_id"]
            label = labels[key]
            bad = classify(PipelineTrace.model_validate(item), label)
            index[batch][key] = dict(slice=label["slice"], modality=label["modality"], bucket=bad["bucket"] if bad else None)
        for wanted, matches, summary in selectors:
            if wanted == batch:
                used = {item["case_id"] for item in rows if item["batch"] == batch}
                item = next(t for t in traces if t["case_id"] not in used and matches(t, labels[t["case_id"]]))
                key = item["case_id"]
                row = project(item, batch=batch, manifest=manifest, case=cases[key], meta=index[batch][key], summary=summary)
                row["freeze_tag"] = "freeze-v2.1-before-heldout"
                rows.append(row)
    save_json(ROOT / "app/web/demo_replay_bundle.json", dict(version=1, cases=rows, index=index))
    print(f"public_replays={len(rows)} indexed_batches={len(index)}")


if __name__ == "__main__":
    main()
