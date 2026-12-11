import argparse
import csv
import re
from collections import Counter
from pathlib import Path

import yaml

from benchmark_common import (
    BENCHMARK, CASE_FIELDS, LABEL_FIELDS, PREP, ROOT, WILD, asset_path, index,
    pii_counts, read_json, read_jsonl, require, save_text,
)


def text_parts(case):
    require(case["text"] is None or isinstance(case["text"], str), "invalid case text")
    require(isinstance(case["messages"], list), "invalid messages")
    return [case["text"] or ""] + [message["text"] for message in case["messages"]]


def grams(text):
    normalized = re.sub(r"\s+", "", text)
    return {normalized[i:i + 3] for i in range(len(normalized) - 2)}


def tree_size(root, *, skip_git=False):
    if not root.exists():
        return 0, 0
    files = [path for path in root.rglob("*")
             if not path.is_dir() and not (skip_git and path.relative_to(root).parts[0] == ".git")]
    return len(files), sum(path.lstat().st_size for path in files)


def validate():
    cases = index(read_jsonl(BENCHMARK / "cases.jsonl"))
    labels = index(read_jsonl(BENCHMARK / "labels.jsonl"))
    require(len(cases) == len(labels) == 352 and list(cases) == list(labels) == sorted(cases), "invalid dataset count, IDs or order")
    boards = yaml.safe_load((ROOT / "policies/board_rules.yaml").read_text(encoding="utf-8"))["board_rules"]
    require(len(boards) == 8, "expected 8 board rules")
    cache = read_json(BENCHMARK / "ocr_cache.json")
    wild_counts, cohort, distribution = Counter(), Counter(), Counter()
    seen_images, image_cases, basic_mixed = set(), 0, []
    pii_cases, ocr_pii_cases = {}, []
    reductions = {"L1": "high", "L2": "medium", "L3": "low"}
    for key, case in cases.items():
        label = labels[key]
        require(case.keys() == CASE_FIELDS and label.keys() == LABEL_FIELDS, "unexpected fields: " + key)
        require(case["board_id"] in boards, "unknown board: " + key)
        require(type(case["is_appeal"]) is bool, "invalid appeal flag: " + key)
        require(isinstance(case["image_paths"], list), "invalid image paths: " + key)
        parts = text_parts(case)
        hits = pii_counts(parts)
        if any(hits.values()):
            pii_cases[key] = hits
        images = case["image_paths"]
        if images:
            image_cases += 1
        for path in images:
            asset_path(path)
            require(path in cache and cache[path]["status"] == "ok", "missing or failed OCR: " + path)
            seen_images.add(path)
        if any(pii_counts([cache[path]["full_text"] for path in images]).values()):
            ocr_pii_cases.append(key)
        slice_name, status, severity, level, domains = (label[name] for name in
            ("slice", "status", "severity", "disposition", "risk_domains"))
        distribution[(slice_name, label["split"], status, level or "null")] += 1
        cohort[slice_name] += 1
        if slice_name == "E_wild_real":
            require(label["split"] == "heldout_wild" and label["modality"] == "text_only" and
                    label["source"] == "public_cold_real" and label["eval_mode"] == "binary_wild" and
                    status in {"safe", "unsafe"} and severity is None and level is None and
                    domains == [] and label["evasion_tags"] == [] and images == [] and
                    case["messages"] == [] and case["board_id"] == "campus_forum_demo" and not case["is_appeal"],
                    "invalid COLD contract: " + key)
            wild_counts[status] += 1
        else:
            valid = (
                (status == "safe" and (level, severity, domains) == ("L4", "none", []))
                or (status == "uncertain" and level == "deferred")
                or (status == "unsafe" and level in reductions and severity == reductions[level] and bool(domains))
            )
            require(valid, "inconsistent campus label: " + key)
            if slice_name != "D_evasion" and label["modality"] == "text_image":
                basic_mixed.append(key)
    require(not pii_cases, "text/messages PII matches: " + ", ".join(sorted(pii_cases)))
    require(cohort == {"A_daily_simulated": 80, "B_targeted_risk": 80, "C_appeal_boundary": 40, "D_evasion": 32, "E_wild_real": 120}, "unexpected slices")
    require(wild_counts == {"safe": 80, "unsafe": 40}, "unexpected COLD balance")
    require(image_cases == 78 and len(cache) == len(seen_images) == 79 and seen_images == cache.keys(), "invalid image coverage")
    require(len(cases["CG-V2-P3-A-014"]["image_paths"]) == 2, "two-image case lost media")
    require(len(basic_mixed) == 40, "expected 40 base text_image cases")
    for path, entry in cache.items():
        require(entry.keys() == {"status", "blocks", "full_text"} and
                entry["full_text"] == "\n".join(entry["blocks"]), "invalid OCR cache entry: " + path)
    review_path = WILD / "wild_120_review.csv"
    require(review_path.read_bytes().startswith(bytes([239, 187, 191])), "review CSV is missing UTF-8 BOM")
    with review_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == ["case_id", "topic", "label", "text"], "bad review CSV columns")
        review = index(list(reader))
    require(set(review) == {key for key, label in labels.items() if label["slice"] == "E_wild_real"}, "bad review CSV coverage")
    require(all(row["text"] == cases[key]["text"] and row["label"] == ("0" if labels[key]["status"] == "safe" else "1") for key, row in review.items()), "review CSV differs from cases")
    precedents = read_jsonl(ROOT / "data/precedents/precedents_v1.jsonl")
    require(len(precedents) == len({row["precedent_id"] for row in precedents}) == 24, "expected 24 unique precedents")
    maximum = (0.0, "", "")
    breaches = []
    heldout = {key: grams("".join(text_parts(cases[key]) + [cache[path]["full_text"] for path in cases[key]["image_paths"]]))
               for key, row in labels.items() if row["split"] in {"heldout_proxy", "heldout_wild"}}
    for precedent in precedents:
        sample = grams(precedent["text_snippet"])
        for key, other in heldout.items():
            union = sample | other
            similarity = len(sample & other) / len(union) if union else 0.0
            result = (similarity, precedent["precedent_id"], key)
            maximum = max(maximum, result)
            if similarity >= 0.30:
                breaches.append(result)
    require(not breaches, f"precedent leakage: count={len(breaches)} maximum={maximum}")
    return cases, cache, basic_mixed, distribution, maximum, len(heldout), ocr_pii_cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--alignment", type=Path)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    cases, cache, mixed, distribution, maximum, heldout_count, ocr_pii_cases = validate()
    print(f"hard checks PASS: cases=352 labels=352 boards=8 image_cases=78 ocr_ok=79 text_messages_pii=0")
    print(f"precedent comparisons={24 * heldout_count} max_jaccard={maximum[0]:.6f} precedent={maximum[1]} case={maximum[2]}")
    if args.check_only:
        return
    require(args.alignment is not None, "review of the seven evasion cases is required for the report")
    rewrites = read_json(PREP / "evasion_text_rewrites.json")
    expected = {key for key, row in rewrites.items() if row["modality"] == "text_image"}
    alignment = read_json(args.alignment)
    require(len(expected) == 7 and expected == alignment.keys(), "wrong alignment coverage")
    suspect = ("图里把", "帖子声称", "未经同意", "没有威胁", "以躲关键词", "图中显示", "图中文字", "作者称", "规避关键词")
    empty = [path for path, row in cache.items() if not row["full_text"].strip()]
    ocr_pii = pii_counts([row["full_text"] for row in cache.values()])
    report = [
        "# CampusGuard v2.0 阶段 1 数据审计", "", "## 硬校验", "",
        "- 352 条推理输入与 352 条评测标签，ID 一一对应且稳定排序。",
        "- 232 条校园案例纳入 130 条基础重写、29 条规避重写和 1 条严重度校准。",
        "- COLD 原文按种子 42 抽样 120 条，含 80 条 safe 和 40 条 unsafe。保留来源二分类标签。",
        "- 8 个版块，78 条带图案例，79 张独立图片，OCR 全部成功。双图案例为 CG-V2-P3-A-014。",
        "- 推理和标签字段严格隔离，校园标签自洽，正文及消息 PII 正则命中 0 次。",
        f"- 24 条先例与 {heldout_count} 条保留集逐一比较。最大字符 3-gram Jaccard 为 {maximum[0]:.6f}（{maximum[1]} / {maximum[2]}），低于 0.30。",
        "", "## 分布", "", "| Slice | Split | Status | Disposition | 数量 |",
        "| --- | --- | --- | --- | ---: |",
    ]
    report.extend("| " + " | ".join((*keys, str(value))) + " |" for keys, value in sorted(distribution.items()))
    report.extend(["", "## OCR 和内容诊断", "", f"- OCR 成功率 79/79。零文字图片 {len(empty)} 张。"])
    report.extend("- " + path for path in empty)
    report.extend([
        f"- OCR PII 正则命中统计为 {ocr_pii}。关联案例 " + ("、".join(ocr_pii_cases) or "无") + "。",
        "", "### 基础图文案例正文关键词筛查", "",
    ])
    suspects = [(key, word) for key in mixed for word in suspect if word in (cases[key]["text"] or "")]
    report.extend([f"- {key} · {word}" for key, word in suspects] or ["- 40 条正文无指定关键词命中。"])
    report.extend(["", "### 7 条重写后的规避图文案例", "", "| Case ID | 状态 | 脱敏说明 |", "| --- | --- | --- |"])
    for key, row in sorted(alignment.items()):
        require(row["status"] in {"aligned", "suspected_conflict", "unverifiable"}, "invalid alignment status")
        report.append(f"| {key} | {row['status']} | {row['note']} |")
    baseline = read_json(args.baseline)
    current_count, current_bytes = tree_size(ROOT, skip_git=True)
    report_path = ROOT / "reports/stage1_data_audit.md"
    if report_path.exists():
        current_bytes -= report_path.stat().st_size
        current_count -= 1
    report.extend([
        "", "## 清理前后体积", "", "| 口径 | 清理前 | 清理后 |", "| --- | ---: | ---: |",
        f"| 工作树文件数（不含 .git） | {baseline['worktree_files']} | {current_count+1} |",
        f"| 工作树大小（不含 .git） | {baseline['worktree_bytes']/1e6:.2f} MB | SIZE_AFTER MB |",
        f"| .git 大小 | {baseline['git_bytes']/1e6:.2f} MB | {tree_size(ROOT/'.git')[1]/1e6:.2f} MB |",
        "",
    ])
    report_path.parent.mkdir(exist_ok=True)
    content = "\n".join(report)
    measured = current_bytes + len(content.encode("utf-8"))
    size = f"{measured/1e6:.2f}"
    measured += len(size) - len("SIZE_AFTER")
    save_text(report_path, content.replace("SIZE_AFTER", f"{measured/1e6:.2f}"))
    print(f"report=reports/stage1_data_audit.md zero_text={len(empty)} base_keyword_hits={len(suspects)} alignment_reviews=7")


if __name__ == "__main__":
    main()
