"""Check historical artifacts for exact normalized text and case-ID overlap."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from eval.runner import ROOT, read_cases, read_labels, save


def fingerprint(value):
    return hashlib.sha256(re.sub(r"\s+", "", value).encode()).digest()


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)


def scan(payload, ids, hashes):
    found_ids = {match.decode() for match in re.findall(rb"CG-WILD-[0-9]{3}(?![0-9])", payload)} & ids
    found_text = set()
    # JSON string escapes are decoded before the exact normalized fingerprint comparison.
    for match in re.finditer(rb'"(?:[^"\\\r\n]|\\.)*"', payload):
        try:
            value = json.loads(match.group())
        except (ValueError, UnicodeError):
            continue
        if len(value) >= 12:
            found_text.update(hashes.get(fingerprint(value), ()))
            # Model-visible inputs can be serialized as a nested JSON string.
            try:
                nested = json.loads(value)
            except ValueError:
                continue
            if isinstance(nested, (dict, list)):
                for item in strings(nested):
                    if len(item) >= 12:
                        found_text.update(hashes.get(fingerprint(item), ()))
    return found_ids | found_text


def main():
    ids = set(read_labels("heldout_wild", allow_heldout=True))
    hashes = {}
    for case in read_cases(ids):
        hashes.setdefault(fingerprint(case.text), set()).add(case.case_id)
    audit = ROOT / "reports/stage4_independence_audit.md"
    historical = ROOT.parent / "CampusGuard_legacy_backup_untracked/files/runs"
    roots = [ROOT / "runs", historical]
    if not all(path.is_dir() for path in roots):
        raise SystemExit("Historical run directories unavailable")
    artifact_count = 0
    run_hits = set()
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix in {".json", ".jsonl", ".csv", ".md", ".txt"}:
                artifact_count += 1
                run_hits.update(scan(path.read_bytes(), ids, hashes))
    git = ["git", "-C", str(ROOT)]
    archive = subprocess.check_output(git + ["rev-parse", "archive-v0-legacy^{}"], text=True).strip()
    objects = subprocess.check_output(git + ["rev-list", "--objects", "--all"], text=True).splitlines()
    legacy_objects = set(subprocess.check_output(git + ["rev-list", "--objects", archive], text=True).splitlines())
    historical_hits = set()
    dataset_only_hits = set()
    git_count = 0
    for line in objects:
        oid, _, name = line.partition(" ")
        if Path(name).suffix not in {".json", ".jsonl", ".csv", ".md", ".txt"}:
            continue
        git_count += 1
        hits = scan(subprocess.check_output(git + ["cat-file", "blob", oid]), ids, hashes)
        if name.startswith("data/benchmark/") and line not in legacy_objects:
            dataset_only_hits.update(hits)
        else:
            historical_hits.update(hits)
    overlap = run_hits | historical_hits
    result = "真实开源零暴露盲测集（以可核验的历史证据和此处指纹口径为限）" if not overlap else "真实开源冻结代理回归集（历史重叠已披露）"
    text = f"""# 阶段 4 留出集独立性核验

- 校园集定位为「V2 未参与调参的冻结校园代理回归集（历史触达已披露）」。96 个 ID 中，74 个在 V0/V1 历史运行出现。58 个见 `g5_heldout_frozen_v1`，16 个见 `model_review_aggregation_real_152_v2`。阶段 1 做过图文与查重审计；V2 架构和阶段 3 模型推理与调参只使用 development。
- COLD 集定位为「{result}」。120 条。按案例 ID 或去除空白后的文本 SHA-256 匹配，扫描服务器当前及归档运行产物 {artifact_count} 份，命中 {len(run_hits)} 个。扫描已知 Git refs 的历史文本对象 {git_count} 个，历史命中 {len(historical_hits)} 个。V2 当前基准自身的收录对象命中 {len(dataset_only_hits)} 个，单列。历史命中并集 {len(overlap)} 个。
- 指纹匹配针对 JSON 字符串值（含嵌套序列化内容）和案例 ID。旧产物若没有保存实际模型请求，无法用这些文件证明历史输入的逐字内容。COLD 参考标签为攻击或冒犯二分类。
"""
    save(audit, text)
    print(f"artifacts={artifact_count} git_objects={git_count} COLD_overlap={len(overlap)}")


if __name__ == "__main__":
    main()
