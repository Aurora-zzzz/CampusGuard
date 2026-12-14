import argparse
import asyncio
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import yaml

from app.config import Config, ROOT
from app.llm_client import LLMClient
from app.pipeline.embedding import EmbeddingClient, RetrievalConfig, normalize
from app.pipeline.orchestrator import Orchestrator
from app.schemas import CaseInput, PipelineTrace
from eval.metrics import evaluate_metrics


SPLITS = ("development", "heldout_proxy", "heldout_wild")
MODES = ("baseline", "cascade", "cascade_rag")
L1_FILES = ("app/config.py", "app/llm_client.py", "app/pipeline/l0_fastpath.py",
            "app/pipeline/stage1_router.py", "prompts/stage1_router.txt", "policies/rules.yaml")
LABEL_PREFIX = re.compile(rb'^\{"case_id": "([A-Z0-9-]+)", "slice": "[A-Za-z0-9_]+", "split": "([a-z_]+)",')
CASE_PREFIX = re.compile(rb'^\{"case_id": "([A-Z0-9-]+)",')


def check_scope(split, allow_heldout=False):
    if split not in SPLITS or (split != "development" and not allow_heldout):
        raise ValueError("Only development is allowed without --allow-heldout")


def read_labels(split="development", ids=None, *, root=ROOT, allow_heldout=False):
    check_scope(split, allow_heldout)
    labels = {}
    with (root / "data/benchmark/labels.jsonl").open("rb") as stream:
        for line in stream:
            if not line.strip():
                continue
            prefix = LABEL_PREFIX.match(line)
            if not prefix:
                raise ValueError("Unrecognized label header; cannot safely select split")
            if prefix[2].decode("ascii") != split:
                continue
            key = prefix[1].decode("ascii")
            if ids is not None and key not in ids:
                continue
            row = json.loads(line)
            if key in labels:
                raise ValueError("Duplicate selected label ID")
            if row["eval_mode"] == "multiclass_campus":
                row["eval_mode"] = "full_multidomain"
            labels[key] = row
    if ids is not None and labels.keys() != ids:
        raise ValueError("Requested IDs are outside selected split or absent")
    return labels


def read_cases(ids, *, root=ROOT):
    cases = {}
    with (root / "data/benchmark/cases.jsonl").open("rb") as stream:
        for line in stream:
            if not line.strip():
                continue
            prefix = CASE_PREFIX.match(line)
            if not prefix:
                raise ValueError("Unrecognized case header; cannot safely select ID")
            key = prefix[1].decode("ascii")
            if key in ids:
                if key in cases:
                    raise ValueError("Duplicate selected case ID")
                cases[key] = CaseInput.model_validate_json(line)
    if cases.keys() != ids:
        raise ValueError("Selected cases are missing")
    return [cases[key] for key in sorted(cases)]


def read_ocr_cache(paths, *, root=ROOT):
    if not paths:
        return {}
    cache = {}
    selected = None
    chunks = []
    with (root / "data/benchmark/ocr_cache.json").open("rb") as stream:
        for line in stream:
            if line.startswith(b'  "'):
                key = json.loads(line.split(b'": {', 1)[0][2:] + b'"')
                selected = key if key in paths else None
                chunks = []
            elif selected is not None:
                if line.rstrip() in (b"  },", b"  }"):
                    cache[selected] = json.loads(b"{" + b"".join(chunks) + b"}")
                    selected = None
                else:
                    chunks.append(line)
    return cache


def save(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)


def save_json(path, data):
    save(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def read_traces(path):
    traces = [PipelineTrace.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len({t.case_id for t in traces}) != len(traces):
        raise ValueError("Duplicate trace ID")
    return traces


def analysis_input(directory, *, split="development", allow_heldout=False):
    check_scope(split, allow_heldout)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["split"] != split:
        raise ValueError("Run split differs from requested split")
    traces = read_traces(directory / "traces.jsonl")
    ids = {t.case_id for t in traces}
    if manifest["status"] != "completed" or ids != set(manifest["selection"]):
        raise ValueError("Run must be complete")
    return traces, read_labels(split, ids=ids, allow_heldout=allow_heldout), manifest


def mock_transport(mode):
    def respond(request):
        payload = json.loads(request.content)
        if mode != "baseline" and "你负责校园内容预筛" in payload["messages"][0]["content"]:
            row = dict(is_likely_safe=True, risk_score=0, candidate_domains=[], brief_cue="offline fixture")
        elif mode == "baseline":
            row = dict(violation_status="not_violation", risk_domains=[], disposition="L4", reasoning="offline fixture")
        else:
            row = dict(violation_status="not_violation", risk_domains=[], severity="none", confidence=1,
                       reasoning="offline fixture", attribution="current_author", evasion_signals=[],
                       key_snippets=[], missing_critical_info=[])
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(row)}}]})
    return httpx.MockTransport(respond)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_commit(tag):
    return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", f"{tag}^{{}}"], text=True).strip()


def check_shared_v21(identity, parent, source, original_commit):
    fields = ("split", "selection", "mock", "model", "endpoint_host", "endpoint_sha256", "routing",
              "selected_input_label_sha256", "dataset_sha256", "thinking_parameters", "node_max_tokens",
              "timeout_s", "input_cny_per_million", "output_cny_per_million")
    if (identity["git_dirty"] or parent.get("git_dirty") is not False
            or parent.get("git_commit") != original_commit or parent.get("mode") != "cascade_rag"
            or parent.get("status") != "completed" or source.parent.name != identity["split"] + "_cascade_rag"
            or any(identity[key] != parent.get(key) for key in fields)
            or any(identity["sha256"][key] != parent.get("sha256", {}).get(key) for key in L1_FILES)):
        raise ValueError("V2.1 source does not match frozen V2.2 L0/L1 identity")


def retrieval_settings(args, api, transport):
    mode = getattr(args, "retrieval_mode", None)
    if not mode or getattr(args, "no_retrieval_gate", False):
        if mode not in (None, "sparse"):
            raise ValueError("Dense and hybrid modes require the calibrated gate")
        return None
    if args.mode != "cascade_rag":
        raise ValueError("Gated retrieval requires cascade_rag")
    config = RetrievalConfig.model_validate(yaml.safe_load((ROOT / "policies/retrieval.yaml").read_text(encoding="utf-8")))
    embedder, vectors = None, None
    if mode in {"dense", "hybrid"}:
        embedder = EmbeddingClient(config, api, ROOT / "runs/_embedding_cache", transport=transport)
        data = json.loads((ROOT / "data/precedents/precedents_embeddings_v1.json").read_text(encoding="utf-8"))
        if (data["model"], data["dim"], data["backend"], data.get("model_fingerprint")) != (
            config.embedding_model, config.embedding_dim, config.backend, config.model_fingerprint,
        ):
            raise ValueError("Precomputed vectors differ from frozen embedding configuration")
        vectors = {key: normalize(vector, config.embedding_dim) for key, vector in data["vectors"].items()}
    return mode, config, embedder, vectors


async def run(args):
    check_scope(args.split, args.allow_heldout)
    config = Config() if args.mock else Config.load()
    if not args.mock and not config.api_key.get_secret_value():
        raise ValueError("Missing DEEPSEEK_API_KEY")
    if args.concurrency < 1 or (args.max_cases is not None and args.max_cases < 1):
        raise ValueError("Concurrency and case limit must be positive")
    ids = {key.strip() for key in args.case_ids.split(",")} if args.case_ids is not None else None
    labels = read_labels(args.split, ids, allow_heldout=args.allow_heldout)
    selection = sorted(labels)[:args.max_cases]
    labels = {key: labels[key] for key in selection}
    cases = read_cases(set(selection))
    client = LLMClient(config, transport=mock_transport(args.mode) if args.mock else None)
    cache = read_ocr_cache({path for case in cases for path in case.image_paths})
    embedding_mock = httpx.MockTransport(lambda _: httpx.Response(503)) if args.mock else None
    retrieval = retrieval_settings(args, config, embedding_mock)
    runner = Orchestrator(client, mode=args.mode, ocr_cache=cache, retrieval=retrieval)
    endpoint = urlsplit(config.base_url)
    paths = sorted([*(ROOT / "prompts").glob("*.txt"), ROOT / "policies/rules.yaml",
                    ROOT / "policies/board_rules.yaml",
                    ROOT / "data/precedents/precedents_v1.jsonl",
                    *(ROOT / "app").rglob("*.py"), *Path(__file__).parent.glob("*.py")])
    identity = {
        "mode": args.mode, "split": args.split, "model": config.model, "mock": args.mock,
        "endpoint_host": endpoint.hostname,
        "endpoint_sha256": hashlib.sha256(config.base_url.encode()).hexdigest(),
        "selection": selection, "routing": runner.routing.model_dump(),
        "git_commit": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
        "sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        "selected_input_label_sha256": hashlib.sha256(json.dumps(
            [[[case.model_dump(mode="json"), labels[case.case_id]] for case in cases], cache],
            ensure_ascii=False, sort_keys=True,
        ).encode("utf-8")).hexdigest(),
        "input_cny_per_million": config.input_cny_per_million,
        "output_cny_per_million": config.output_cny_per_million,
        "timeout_s": config.timeout_s,
        "thinking_parameters": config.thinking_parameters,
        "node_max_tokens": config.node_max_tokens,
        "git_dirty": bool(subprocess.check_output(
            ["git", "-C", str(ROOT), "status", "--porcelain"], text=True).strip()),
    }
    if retrieval:
        identity.update(retrieval_mode=retrieval[0], retrieval_gate_enabled=True,
                        embedding_model=retrieval[1].embedding_model, embedding_dim=retrieval[1].embedding_dim,
                        embedding_backend=retrieval[1].backend,
                        retrieval_yaml_sha256=digest(ROOT / "policies/retrieval.yaml"),
                        precedent_vectors_sha256=digest(ROOT / "data/precedents/precedents_embeddings_v1.json"))
    if args.split != "development":
        if identity["git_dirty"]:
            raise ValueError("Heldout evaluation requires a clean worktree")
        frozen = frozen_commit("freeze-v2.2-before-ablation" if retrieval else "freeze-v2.1-before-heldout")
        if frozen != identity["git_commit"]:
            raise ValueError("Heldout evaluation requires the frozen commit")
        identity["dataset_sha256"] = {
            name: hashlib.sha256((ROOT / "data/benchmark" / name).read_bytes()).hexdigest()
            for name in ("cases.jsonl", "labels.jsonl", "ocr_cache.json")
        }
    source = getattr(args, "reuse_l1_from", None)
    if retrieval and args.split != "development" and (source is None or config.thinking_profile != "A" or args.concurrency != 6):
        raise ValueError("Frozen gated experiments require shared L1, profile A and concurrency 6")
    shared = {}
    if source is not None:
        if args.mode == "baseline" or source.name != "traces.jsonl":
            raise ValueError("Shared L1 requires a cascade mode and a traces.jsonl source")
        parent = json.loads(source.with_name("manifest.json").read_text(encoding="utf-8"))
        if retrieval and args.split != "development":
            check_shared_v21(identity, parent, source, frozen_commit("freeze-v2.1-before-heldout"))
        elif (parent.get("status") != "completed" or parent.get("mode") not in {"cascade", "cascade_rag"}
                or parent.get("mode") == args.mode
                or any(parent.get(k) != v for k, v in identity.items() if k != "mode")):
            raise ValueError("Shared L1 provenance differs from current run")
        shared = {t.case_id: t for t in read_traces(source)}
        if shared.keys() != labels.keys() or any(t.mode != parent["mode"] for t in shared.values()):
            raise ValueError("Shared L1 trace coverage or mode mismatch")
        identity["shared_l1_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
        identity["shared_l1_manifest_sha256"] = digest(source.with_name("manifest.json"))
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    manifest_path, trace_path = out / "manifest.json", out / "traces.jsonl"
    results = {}
    previous = None
    if args.resume:
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if any(previous.get(key) != value for key, value in identity.items()):
            raise ValueError("Resume manifest differs from selected configuration")
        if trace_path.exists():
            results = {t.case_id: t for t in read_traces(trace_path)}
        if not results.keys() <= labels.keys() or any(t.mode != args.mode for t in results.values()):
            raise ValueError("Unexpected resume traces")
    elif any(out.iterdir()):
        raise ValueError("Output directory must be empty without --resume")
    totals = dict((previous or {}).get("usage", {"requests": 0, "input_tokens": 0, "output_tokens": 0, "cost_cny": 0.0}))
    embedding_totals = {key: 0 for key in ("requests", "model_calls", "cache_hits", "input_tokens", "cost_cny", "errors")}
    manifest = {**identity, "started_at": (previous or {}).get("started_at") or datetime.now(timezone.utc).isoformat(),
                "status": "running", "usage": totals, "embedding_usage": embedding_totals}
    save_json(manifest_path, manifest)
    pending = [case for case in cases if case.case_id not in results]
    permit = asyncio.Semaphore(args.concurrency)

    async def execute(case):
        async with permit:
            return await runner.run_case(case, reuse_l1=shared.get(case.case_id))

    tasks = [asyncio.create_task(execute(case)) for case in pending]
    try:
        for task in asyncio.as_completed(tasks):
            trace = await task
            results[trace.case_id] = trace
            billed = [c for c in trace.costs if not shared or c.node != "stage1"]
            totals["requests"] += len(billed)
            totals["input_tokens"] += sum(cost.input_tokens for cost in billed)
            totals["output_tokens"] += sum(cost.output_tokens for cost in billed)
            totals["cost_cny"] += sum(cost.cost_cny for cost in billed)
            save(trace_path, "".join(results[key].model_dump_json() + "\n" for key in sorted(results)))
            save_json(manifest_path, manifest)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    metrics = evaluate_metrics(list(results.values()), labels)
    embedding_totals.update(
        model_calls=sum(t.embedding_model_calls for t in results.values()),
        cache_hits=sum(t.embedding_cache_hits for t in results.values()),
        input_tokens=sum(c.input_tokens for t in results.values() for c in t.embedding_costs),
        cost_cny=sum(c.cost_cny for t in results.values() for c in t.embedding_costs),
        errors=sum(bool(t.retrieval_error) for t in results.values()),
    )
    embedding_totals["requests"] = sum(len(t.embedding_costs) for t in results.values()) - embedding_totals["model_calls"]
    manifest["new_llm_truncated"] = sum(c.finish_reason == "length" for t in results.values()
                                         for c in t.costs if not shared or c.node != "stage1")
    metrics["run_usage"] = totals
    save_json(out / "metrics.json", metrics)
    overall = metrics["overall"]
    exact_match = overall["disposition_exact_match"]
    exact_text = f"{exact_match:.2%}" if exact_match is not None else "N/A (binary_wild)" if args.split == "heldout_wild" else "N/A"
    save(out / "report.md", "\n".join([
        f"# {args.mode} / {args.split}", "",
        f"- 样本 {len(selection)}。Mock={args.mock}。校园参考指标为 synthetic-reference proxy。",
        f"- 自动召回 {overall['auto_recall']:.2%}，含转审安全召回 {overall['total_safety_recall']:.2%}。",
        f"- 严格误伤率 {overall['strict_fpr']:.2%}，档位完全匹配 {exact_text}。",
        f"- 累计请求 {totals['requests']}，输入 Token {totals['input_tokens']}，输出 Token {totals['output_tokens']}，估算 ¥{totals['cost_cny']:.6f}。", "",
    ]))
    manifest["status"] = "completed"
    manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    save_json(manifest_path, manifest)
    print(f"cases={len(selection)} requests={totals['requests']} input_tokens={totals['input_tokens']} "
          f"output_tokens={totals['output_tokens']} cost_cny={totals['cost_cny']:.6f}")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=MODES, required=True)
    parser.add_argument("--split", choices=SPLITS, default="development")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--concurrency", type=int, default=6)
    parser.add_argument("--max-cases", type=int)
    parser.add_argument("--case-ids")
    parser.add_argument("--reuse-l1-from", type=Path)
    parser.add_argument("--retrieval-mode", choices=("sparse", "dense", "hybrid"))
    parser.add_argument("--no-retrieval-gate", action="store_true")
    for flag in ("resume", "mock", "allow-heldout"):
        parser.add_argument("--" + flag, action="store_true")
    args = parser.parse_args(argv)
    try:
        check_scope(args.split, args.allow_heldout)
        asyncio.run(run(args))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
