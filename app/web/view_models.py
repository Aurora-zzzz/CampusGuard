"""Read-only view data. Screen sharing uses an explicit structural allowlist."""
import json
from pathlib import Path

from app.config import ROOT
from app.schemas import PipelineTrace


REPORTS = {
    "开发集演进": "stage3_dev_iteration_v1_to_v2.md",
    "校园回归集": "stage4_heldout_proxy_ablation.md",
    "COLD 盲测集": "stage4_heldout_wild_ablation.md",
    "阈值扫描": "stage3_dev_threshold_sweep_v2.md",
    "离线放量评审": "stage4_shadow_launch_readiness.md",
    "V2.2 Hybrid RAG 消融": "stage5_v2_2_hybrid_rag_ablation.md",
    "门控阈值校准": "stage5_v2_2_gate_calibration.md",
}
FIELDS = {
    "l0": ("media_status", "privacy_signals", "emergency_hit", "emergency_suppressed_by_protective_cue", "latency_ms"),
    "stage1": ("is_likely_safe", "risk_score", "candidate_domains", "short_circuited", "parse_repaired"),
    "stage2": ("violation_status", "risk_domains", "severity", "confidence", "attribution",
               "retrieved_precedent_ids", "parse_repaired", "retrieval_mode", "retrieval_gate_enabled",
               "retrieval_error"),
    "baseline": ("violation_status", "risk_domains", "disposition", "parse_repaired"),
    "decision": ("disposition", "decision_status", "is_temporary", "review_required", "review_reason", "matched_policy_rule", "risk_domains"),
}
COST_FIELDS = ("node", "attempt", "latency_ms", "input_tokens", "output_tokens", "reasoning_tokens", "cost_cny", "finish_reason")


def read(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def pick(row, keys):
    return {key: row.get(key) for key in keys} if row is not None else None


def model_info(manifest):
    caps = manifest.get("node_max_tokens") or {}
    thinking = manifest.get("thinking_parameters")
    profile = "A" if thinking == {"enable_thinking": False} and caps.get("stage1") == 384 else (
        "B" if thinking == {} and caps.get("stage1") == 1024 else None)
    return dict(model=manifest.get("model"), cutoff=(manifest.get("routing") or {}).get("l1_safe_cutoff"),
                thinking_profile=profile, thinking_parameters=thinking, node_max_tokens=caps,
                commit=manifest.get("git_commit"))


def project(trace, *, batch, manifest, case=None, meta=None, summary=None):
    case, meta = case or {}, meta or {}
    images = case.get("image_paths", [])
    row = dict(case_id=trace["case_id"], batch=batch, config=model_info(manifest),
               split=manifest.get("split"), mode=trace.get("mode"), slice=meta.get("slice"),
               modality=meta.get("modality"), image_count=len(images), board_id=case.get("board_id"),
               is_appeal=trace.get("is_appeal"), bucket=meta.get("bucket"),
               summary=summary, historical_latency_ms=trace.get("total_latency_ms", trace.get("elapsed_ms")),
               llm_request_count=trace.get("llm_request_count"), total_tokens=trace.get("total_tokens"),
               total_cost_cny=trace.get("total_cost_cny"), costs=[pick(c, COST_FIELDS) for c in trace.get("costs", [])])
    row.update({name: pick(trace.get(name), keys) for name, keys in FIELDS.items()})
    if row["stage2"] is not None:
        row["stage2"]["retrieved_precedent_scores"] = [
            pick(item, ("precedent_id", "sparse_score", "dense_score", "fusion_score"))
            for item in trace["stage2"].get("retrieved_precedent_scores", [])
        ]
    row["retrieval_gate_applied"] = bool(trace.get("retrieval_gate_applied"))
    row["retrieved_ids"] = trace.get("retrieved_ids", [])
    row["errors"] = {key: trace[key] for key in ("stage1_error", "stage2_error", "baseline_error") if trace.get(key)}
    if trace.get("retrieval_error"):
        row["errors"]["retrieval_error"] = trace["retrieval_error"]
    return row


def replay_options(root=ROOT):
    return sorted(path.parent.name for path in (root / "runs").glob("*/traces.jsonl")
                  if (path.parent / "manifest.json").is_file())


def load_replays(batch=None, *, root=ROOT, reveal=False):
    pack = read(root / "app/web/demo_replay_bundle.json", {})
    bundled = pack.get("cases", [])
    try:
        if batch not in replay_options(root):
            return bundled, "脱敏发布回放包"
        run = root / "runs" / batch
        manifest = read(run / "manifest.json")
        traces = [json.loads(line) for line in (run / "traces.jsonl").read_text(encoding="utf-8").splitlines() if line]
        ids = {t["case_id"] for t in traces}
        with (root / "data/benchmark/cases.jsonl").open(encoding="utf-8") as stream:
            cases = {row["case_id"]: row for line in stream if line.strip()
                     if (row := json.loads(line))["case_id"] in ids}
        # Report annotations contain only IDs, slice, modality and diagnostic bucket.
        index = pack.get("index", {}).get(batch, {})
        existing = {row["case_id"]: row for row in bundled if row["batch"] == batch}
        records = []
        for item in traces:
            key = item["case_id"]
            case = cases.get(key, {})
            curated = existing.get(key, {})
            meta = {**index.get(key, {}), **{k: curated[k] for k in ("slice", "modality", "bucket") if k in curated}}
            record = project(item, batch=batch, manifest=manifest, case=case, meta=meta, summary=curated.get("summary"))
            if reveal:
                record["private"] = dict(text=case.get("text"), messages=case.get("messages"),
                    image_paths=case.get("image_paths", []), ocr=item["l0"].get("ocr_texts"),
                    reasoning=(item.get("stage2") or item.get("baseline") or {}).get("reasoning"))
            records.append(record)
        return records, f"本地历史记录 · {batch}"
    except (OSError, ValueError, TypeError, KeyError):
        return bundled, "本地运行文件不可用，已加载脱敏发布回放包"


def filter_cases(rows, **filters):
    return [row for row in rows if all(
        value is None or ((row["decision"].get("disposition") or "deferred") if key == "disposition" else row.get(key)) == value
        for key, value in filters.items())]


def dashboard(root=ROOT):
    result = {}
    for title, name in REPORTS.items():
        try:
            result[title] = (root / "reports" / name).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            result[title] = None
    return result
