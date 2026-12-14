import asyncio

import httpx
import pytest

from app.config import Config
from app.pipeline.embedding import EmbeddingClient, RetrievalConfig
from app.pipeline.precedent_store import PrecedentStore
from eval.runner import L1_FILES, check_shared_v21


def gates():
    return RetrievalConfig(backend="compatible", embedding_model="test", embedding_dim=2,
                           min_sparse_score=.4, min_dense_score=.6, hybrid_min_dense=.7,
                           hybrid_min_sparse=.4, embedding_cny_per_million=2)


def test_rrf_only_ranks_gated_same_domain_candidates():
    a, b, c, d = [dict(precedent_id=k, is_positive=True, risk_domain=domain) for k, domain in
                  [("a", "one"), ("b", "one"), ("c", "one"), ("d", "two")]]
    store = PrecedentStore([])
    scores = [(d, .9, .9), (a, .8, 0), (b, .1, .8), (c, .3, .5)]
    rows, evidence = store.retrieve_gated(scores, {"one"}, "hybrid", gates())
    assert rows == [b, a]
    assert evidence[1]["fusion_score"] == pytest.approx(1 / 61)
    assert store.retrieve_gated([(c, .2, .1)], {"one"}, "dense", gates()) == ([], [])


def test_embedding_separate_meter_cache_and_failure(tmp_path):
    def respond(request):
        if b'"fail"' in request.content:
            return httpx.Response(503)
        return httpx.Response(200, json={"data": [{"embedding": [3, 4]}], "usage": {"prompt_tokens": 10}})

    async def run():
        embed = EmbeddingClient(gates(), Config(), tmp_path, transport=httpx.MockTransport(respond))
        value, error, cost, hit = await embed.embed("known")
        assert value == [.6, .8] and error is None and not hit
        assert cost.input_tokens == 10 and cost.cost_cny == pytest.approx(.00002)
        assert (await embed.embed("known"))[1:] == (None, None, True)
        value, error, cost, hit = await embed.embed("fail")
        assert value is None and error == "embedding_http_error" and cost.input_tokens == 0 and not hit
    asyncio.run(run())


def test_v21_shared_l1_rejects_ocr_or_router_changes(tmp_path):
    fields = ("selection", "mock", "model", "endpoint_host", "endpoint_sha256", "routing",
              "selected_input_label_sha256", "dataset_sha256", "thinking_parameters", "node_max_tokens",
              "timeout_s", "input_cny_per_million", "output_cny_per_million")
    current = dict.fromkeys(fields, "same")
    current.update(git_dirty=False, split="heldout_proxy", sha256=dict.fromkeys(L1_FILES, "same"))
    source = tmp_path / "heldout_proxy_cascade_rag" / "traces.jsonl"
    past = dict(current, git_commit="old", mode="cascade_rag", status="completed")
    check_shared_v21(current, past, source, "old")
    with pytest.raises(ValueError):
        check_shared_v21(current, dict(past, selected_input_label_sha256="changed"), source, "old")
    with pytest.raises(ValueError):
        check_shared_v21(current, dict(past, sha256={**past["sha256"], L1_FILES[-1]: "changed"}), source, "old")
