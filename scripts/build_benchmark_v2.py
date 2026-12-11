"""Build the benchmark from the archived RouteA 232 case/reference JSONL files.

Restore both source files into data/benchmark/_raw_232/ before rebuilding.
The server archive and its verified backup contain the original source files.
"""

import csv
import io
import json
import random
from collections import Counter, defaultdict

from benchmark_common import (
    BENCHMARK, KEEP_EVASION, PREP, RAW, WILD, asset_path, index, pii_counts, read_json,
    read_jsonl, require, save_text,
)


def campus():
    cases = index(read_jsonl(RAW / "cases_232.jsonl"))
    refs = index(read_jsonl(RAW / "references_232.jsonl"))
    base = read_json(PREP / "base_text_only_rewrites_130.json")
    evasion = read_json(PREP / "evasion_text_rewrites.json")
    fixes = read_json(PREP / "label_fixes.json")
    require(len(cases) == 232 and cases.keys() == refs.keys(), "invalid RouteA case/reference IDs")
    evasion_ids = {key for key, ref in refs.items() if ref["primary_set"] == "D_evasion_supplement"}
    base_ids = {key for key, ref in refs.items() if key not in evasion_ids and ref["modality"] == "text_only"}
    require(len(base_ids) == 130 and base.keys() == base_ids, "invalid base rewrite coverage")
    require(len(evasion_ids) == 32 and evasion.keys() == evasion_ids - KEEP_EVASION, "invalid evasion rewrite coverage")
    require(Counter(refs[key]["modality"] for key in evasion) == {"text_only": 22, "text_image": 7}, "invalid evasion rewrite modalities")
    require(all(key == row["case_id"] for patch in (base, evasion) for key, row in patch.items()), "rewrite case_id mismatch")
    require(set(fixes) == {"CG-V2-P3-C-006"}, "unexpected label patch")
    fix = fixes["CG-V2-P3-C-006"]
    require(fix["field"] == "severity" and fix["new_value"] == "medium" and fix["disposition"] == "L2", "invalid label patch")
    result = []
    for key, case in cases.items():
        ref = refs[key]
        raw = case["input"]
        slice_name = "D_evasion" if key in evasion_ids else ref["primary_set"]
        require(case["split"] == ref["split"], "split mismatch: " + key)
        paths = [item["path_or_ref"] for item in sorted(raw.get("media") or [], key=lambda item: item["order"])]
        for path in paths:
            asset_path(path)
        text = raw.get("text")
        messages = raw.get("messages") or []
        board = raw.get("board_id")
        appeal = slice_name == "C_appeal_boundary"
        if key in base:
            patch = base[key]
            text, messages, board, appeal = (patch[name] for name in ("new_text", "messages", "board_id", "is_appeal"))
        if key in evasion:
            text = evasion[key]["new_text"]
        severity = ref["severity"]
        if key in fixes:
            require(ref["disposition"] == "L2" and severity in (fix["old_value"], fix["new_value"]), "label patch precondition failed")
            severity = fix["new_value"]
        result.append((
            dict(case_id=key, text=text, messages=messages, image_paths=paths, board_id=board, is_appeal=appeal),
            dict(case_id=key, slice=slice_name, split=ref["split"], modality=ref["modality"],
                 source="synthetic_campus", eval_mode="multiclass_campus", status=ref["moderation_status"],
                 risk_domains=ref["risk_domains"], severity=severity, disposition=ref["disposition"],
                 evasion_tags=ref.get("evasion_tags") or []),
        ))
    return result


def wild():
    unique = {}
    conflicting = set()
    with (WILD / "test.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        require(set(rows.fieldnames or []) >= {"topic", "label", "TEXT"}, "COLD columns changed")
        for row in rows:
            text = (row["TEXT"] or "").strip()
            if not 12 <= len(text) <= 200 or any(pii_counts([text]).values()):
                continue
            label = row["label"]
            require(label in ("0", "1"), "unexpected COLD label")
            topic = (row["topic"] or "").strip()
            require(bool(topic), "missing COLD topic")
            if text in unique and unique[text][0] != label:
                conflicting.add(text)
            unique.setdefault(text, (label, topic))
    rng = random.Random(42)
    selected = []
    for label, count in (("0", 80), ("1", 40)):
        topics = defaultdict(list)
        for text, (actual, topic) in sorted(unique.items()):
            if actual == label and text not in conflicting:
                topics[topic].append(text)
        for texts in topics.values():
            rng.shuffle(texts)
        group = []
        order = sorted(topics)
        while len(group) < count:
            rng.shuffle(order)
            before = len(group)
            for topic in order:
                if topics[topic]:
                    group.append((label, topic, topics[topic].pop()))
                if len(group) == count:
                    break
            require(len(group) > before, "insufficient eligible COLD rows")
        selected.extend(group)
    review = io.StringIO(newline="")
    writer = csv.writer(review, lineterminator="\n")
    writer.writerow(["case_id", "topic", "label", "text"])
    result = []
    for i, (label, topic, text) in enumerate(selected, 1):
        key = f"CG-WILD-{i:03d}"
        writer.writerow([key, topic, label, text])
        result.append((
            dict(case_id=key, text=text, messages=[], image_paths=[], board_id="campus_forum_demo", is_appeal=False),
            dict(case_id=key, slice="E_wild_real", split="heldout_wild", modality="text_only",
                 source="public_cold_real", eval_mode="binary_wild", status="safe" if label == "0" else "unsafe",
                 risk_domains=[], severity=None, disposition=None, evasion_tags=[]),
        ))
    return result, review.getvalue()


def main():
    campus_rows = campus()
    wild_rows, review = wild()
    rows = sorted(campus_rows + wild_rows, key=lambda pair: pair[0]["case_id"])
    require(len(rows) == 352, "expected 352 rows")
    for i, name in enumerate(("cases.jsonl", "labels.jsonl")):
        save_text(BENCHMARK / name, "".join(json.dumps(row[i], ensure_ascii=False) + "\n" for row in rows))
    path = WILD / "wild_120_review.csv"
    if path.exists():
        require(path.read_bytes() == review.encode("utf-8-sig"), "existing review CSV differs; preserve it before replacing")
    else:
        save_text(path, review, encoding="utf-8-sig")
    print("campus=232 base_rewritten=130 evasion_rewritten=29 severity_fixes=1")
    print("wild=120 safe=80 unsafe=40 seed=42")
    print("cases.jsonl=352 labels.jsonl=352 wild_120_review.csv=120")


if __name__ == "__main__":
    main()
