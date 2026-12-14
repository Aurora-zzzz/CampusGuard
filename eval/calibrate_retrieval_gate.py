import argparse
import asyncio
import hashlib
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml

from app.config import Config, ROOT, load_policies
from app.pipeline.embedding import EmbeddingClient, RetrievalConfig
from app.pipeline.l0_fastpath import L0Fastpath
from app.pipeline.precedent_store import PrecedentStore
from app.pipeline.stage2_judge import retrieval_query
from eval.runner import read_cases, read_labels, read_ocr_cache, save_json, save


def split_queries(labels):
    strata = defaultdict(list)
    for key, row in labels.items():
        strata[row["slice"], tuple(sorted(row["risk_domains"]))].append(key)
    validation = set()
    singles = []
    order = lambda key: hashlib.sha256(("v2.2-gate-fold:" + key).encode()).digest()
    for group in strata.values():
        keys = sorted(group, key=order)
        if len(keys) == 1:
            singles.extend(keys)
        else:
            validation.update(keys[:max(1, round(len(keys) * 0.35))])
    validation.update(sorted(singles, key=order)[:round(len(singles) * 0.35)])
    return set(labels) - validation, validation


def pair_groups(scores, label):
    for row, sparse, dense in scores:
        same_domain = row["risk_domain"] in label["risk_domains"]
        if sparse > 0.5:
            yield "near", sparse, dense
        elif same_domain and label["slice"] != "A_daily_simulated":
            yield "positive", sparse, dense
        else:
            yield "negative", sparse, dense


def fit(pairs):
    positive = np.array([[s, d] for tag, s, d in pairs if tag == "positive"])
    negative = np.array([[s, d] for tag, s, d in pairs if tag == "negative"])
    if not len(positive) or not len(negative):
        raise ValueError("Both positive and negative pairs are required")
    grid = [0.01, *[i / 100 for i in range(2, 101)], 1.01]
    p = [(positive[:, index] >= np.array(grid)[:, None]) for index in (0, 1)]
    n = [(negative[:, index] >= np.array(grid)[:, None]) for index in (0, 1)]
    # A conservative 5% calibration budget leaves room for the separate 10% validation check.
    def best(trials):
        return max((pos, -neg, *thresholds) for pos, neg, *thresholds in trials
                   if neg <= len(negative) * 0.05)[2:]

    sparse, = best((int(a.sum()), int(b.sum()), t) for t, a, b in zip(grid, p[0], n[0], strict=True))
    dense, = best((int(a.sum()), int(b.sum()), t) for t, a, b in zip(grid, p[1], n[1], strict=True))
    hybrid_s, hybrid_d = best(
        (int((a | c).sum()), int((b | e).sum()), s, d)
        for s, a, b in zip(grid, p[0], n[0], strict=True)
        for d, c, e in zip(grid, p[1], n[1], strict=True)
    )
    return dict(min_sparse_score=sparse, min_dense_score=dense,
                hybrid_min_sparse=hybrid_s, hybrid_min_dense=hybrid_d)


def evaluate(pairs, gates):
    result = {}
    for group in ("positive", "negative", "near"):
        values = [(s, d) for key, s, d in pairs if key == group]
        result[group] = dict(total=len(values),
            sparse=sum(s >= gates["min_sparse_score"] for s, _ in values),
            dense=sum(d >= gates["min_dense_score"] for _, d in values),
            hybrid=sum(s >= gates["hybrid_min_sparse"] or d >= gates["hybrid_min_dense"] for s, d in values))
    return result


async def run(settings):
    store = PrecedentStore.load(ROOT / "data/precedents/precedents_v1.jsonl")
    labels = read_labels("development")
    if len(labels) != 136 or len(store.rows) != 24:
        raise ValueError("Unexpected calibration scope")
    cases = read_cases(set(labels))
    cache = read_ocr_cache({image for case in cases for image in case.image_paths})
    l0 = L0Fastpath(cache, load_policies()[0]["emergency_patterns"])
    client = EmbeddingClient(settings, Config.load(), ROOT / "runs/_embedding_cache")
    usage = dict(attempts=0, cache_hits=0, input_tokens=0, estimated_cost_cny=0)

    async def vector(text):
        value, error, cost, hit = await client.embed(text)
        if error:
            raise ValueError(error)
        usage["cache_hits"] += int(hit)
        if cost:
            usage["attempts"] += 1
            usage["input_tokens"] += cost.input_tokens
            usage["estimated_cost_cny"] += cost.cost_cny
        return value

    vectors = {row["precedent_id"]: await vector(row["text_snippet"]) for row in store.rows}
    calibration, validation = split_queries(labels)
    folds = {"calibration": [], "validation": []}
    for case in cases:
        query = retrieval_query(case, l0.run(case))
        dense = await vector(query) if query.strip() else [0.0] * settings.embedding_dim
        fold = "calibration" if case.case_id in calibration else "validation"
        folds[fold].extend(pair_groups(store.scores(query, dense, vectors), labels[case.case_id]))
    gates = fit(folds["calibration"])
    verification = {key: evaluate(pairs, gates) for key, pairs in folds.items()}
    negatives = verification["validation"]["negative"]
    passed = bool(negatives["total"] and max(negatives[m] for m in ("sparse", "dense", "hybrid")) / negatives["total"] <= 0.10)
    report = dict(thresholds=gates, folds=verification, calibration_ids=sorted(calibration),
                  validation_ids=sorted(validation), usage=usage, validation_passed=passed,
                  backend=settings.backend, embedding_model=settings.embedding_model, dim=settings.embedding_dim)
    path = ROOT / "reports/stage5_v2_2_gate_calibration"
    save_json(path.with_suffix(".json"), report)
    lines = ["# V2.2 门控校准", "",
             f"开发集按查询切分，校准 {len(calibration)} 条，验证 {len(validation)} 条。",
             "有效对用非近邻同域作为代理标签。同查询的所有配对归入同一折。",
             f"Embedding {settings.backend} / {settings.embedding_model} / {settings.embedding_dim} 维。",
             f"阈值 {gates}。验证折负对通过率门槛 10%，{'PASS' if passed else 'FAIL'}。", "",
             "| 折 | 分组 | 总对数 | Sparse 通过 | Dense 通过 | Hybrid 通过 |",
             "| --- | --- | ---: | ---: | ---: | ---: |"]
    for fold, groups in verification.items():
        for group, data in groups.items():
            lines.append(f"| {fold} | {group} | {data['total']} | {data['sparse']} | {data['dense']} | {data['hybrid']} |")
    save(path.with_suffix(".md"), "\n".join(lines) + "\n")
    if not passed:
        raise ValueError("Frozen selection rule failed the independent development validation fold")
    updated = settings.model_copy(update=gates)
    save(ROOT / "policies/retrieval.yaml", yaml.safe_dump(updated.model_dump(), sort_keys=True))
    save_json(ROOT / "data/precedents/precedents_embeddings_v1.json",
              dict(model=settings.embedding_model, dim=settings.embedding_dim, backend=settings.backend,
                   model_fingerprint=settings.model_fingerprint, vectors=vectors))
    print(f"validation_passed={passed} thresholds={gates} usage={usage}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=("local", "compatible"), required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--dim", type=int, required=True)
    parser.add_argument("--price", type=float)
    parser.add_argument("--model-fingerprint")
    args = parser.parse_args()
    asyncio.run(run(RetrievalConfig(
        backend=args.backend, embedding_model=args.model, embedding_dim=args.dim,
        embedding_cny_per_million=args.price, model_fingerprint=args.model_fingerprint,
        min_sparse_score=1.01, min_dense_score=1.01, hybrid_min_dense=1.01, hybrid_min_sparse=1.01,
    )))
