import asyncio
import json
from pathlib import Path
from time import perf_counter
from typing import Literal

from app.config import ROOT, Routing, load_policies
from app.llm_client import LLMClient
from app.pipeline.l0_fastpath import L0Fastpath
from app.pipeline.precedent_store import PrecedentStore
from app.pipeline.stage1_router import case_context, route
from app.pipeline.stage2_judge import domain_block, judge
from app.pipeline.stage3_policy import baseline_decision, evaluate
from app.schemas import BaselineSingleResult, CaseInput, PipelineTrace, RiskDomain


Mode = Literal["baseline", "cascade", "cascade_rag"]


class Orchestrator:
    def __init__(
        self, client: LLMClient, *, mode: Mode, root: Path = ROOT,
        routing_overrides: dict[str, float] | None = None, live_ocr=None, ocr_cache: dict | None = None,
        retrieval=None,
    ):
        if mode not in ("baseline", "cascade", "cascade_rag"):
            raise ValueError("unknown pipeline mode")
        self.client, self.mode = client, mode
        self.retrieval = retrieval
        rules, self.boards = load_policies(root)
        self.routing = Routing.model_validate({**rules["routing"], **(routing_overrides or {})})
        self.domains, self.matrix = rules["domain_rules"], rules["disposition_matrix"]
        self.emergency_domains = {row["id"]: row["domain"] for row in rules["emergency_patterns"]}
        cache = ocr_cache if ocr_cache is not None else json.loads(
            (root / "data/benchmark/ocr_cache.json").read_text(encoding="utf-8"),
        )
        self.l0 = L0Fastpath(cache, [] if mode == "baseline" else rules["emergency_patterns"], live_ocr=live_ocr)
        self.precedents = (PrecedentStore.load(root / "data/precedents/precedents_v1.jsonl")
                           if mode == "cascade_rag" else PrecedentStore([]))
        names = ["baseline_single"] if mode == "baseline" else ["stage1_router", "stage2_judge"]
        self.prompts = {name: (root / "prompts" / f"{name}.txt").read_text(encoding="utf-8") for name in names}

    async def run_case(self, case: CaseInput, *, reuse_l1: PipelineTrace | None = None) -> PipelineTrace:
        start = perf_counter()
        if reuse_l1 and (self.mode == "baseline" or reuse_l1.mode == "baseline"
                         or reuse_l1.case_id != case.case_id or reuse_l1.is_appeal != case.is_appeal):
            raise ValueError("Incompatible shared L1 trace")
        l0 = reuse_l1.l0 if reuse_l1 else self.l0.run(case)
        board = self.boards.get(case.board_id, "当前版规未提供。")
        first = second = single = None
        ids, retrieval_error, embedding_cost, embedding_hit = [], None, None, False
        if self.mode == "baseline":
            system = self.prompts["baseline_single"].format(
                board_rule=board, active_domain_rules=domain_block(self.domains, set(RiskDomain)),
            )
            single = await self.client.complete_json_with_repair(
                system, case_context(case, l0), BaselineSingleResult, self.client.config.node_max_tokens["baseline"], node="baseline",
            )
            if single.parsed is not None:
                single.parsed = single.parsed.model_copy(update={"parse_repaired": single.parse_repaired, "error": None})
            result = baseline_decision(l0, single.parsed)
        else:
            if not l0.emergency_hit and reuse_l1 is None:
                first = await route(self.client, self.prompts["stage1_router"], case, l0, self.routing)
            triage = reuse_l1.stage1 if reuse_l1 else first.parsed if first else None
            short_circuited = bool(triage and triage.short_circuited)
            if not l0.emergency_hit and not short_circuited:
                second, (ids, retrieval_error, embedding_cost, embedding_hit) = await judge(
                    self.client, self.prompts["stage2_judge"], case, l0, triage.candidate_domains if triage else [],
                    self.domains, board, self.precedents, enable_rag=self.mode == "cascade_rag",
                    retrieval=self.retrieval,
                )
            result = evaluate(
                l0, short_circuited=short_circuited, judged=second.parsed if second else None,
                routing=self.routing, matrix=self.matrix, emergency_domain=self.emergency_domains.get(l0.emergency_hit),
            )
        calls = [call for call in (first, second, single) if call is not None]
        shared = [cost for cost in reuse_l1.costs if cost.node == "stage1"] if reuse_l1 else []
        return PipelineTrace(
            case_id=case.case_id, is_appeal=case.is_appeal, mode=self.mode, l0=l0, decision=result,
            stage1=reuse_l1.stage1 if reuse_l1 else first.parsed if first else None,
            stage1_error=reuse_l1.stage1_error if reuse_l1 else first.error_code if first else None,
            stage2=second.parsed if second else None, stage2_error=second.error_code if second else None,
            baseline=single.parsed if single else None, baseline_error=single.error_code if single else None,
            costs=[*shared, *(cost for call in calls for cost in call.costs)],
            llm_request_count=len(shared) + sum(call.request_count for call in calls),
            retrieved_ids=ids,
            retrieval_error=retrieval_error,
            retrieval_gate_applied=self.retrieval is not None and second is not None,
            embedding_cache_hits=int(embedding_hit),
            embedding_model_calls=int(embedding_cost is not None and self.retrieval[2].config.backend == "local"),
            embedding_costs=[embedding_cost] if embedding_cost is not None else [],
            elapsed_ms=(perf_counter() - start) * 1000 + (l0.latency_ms + sum(c.latency_ms for c in shared) if reuse_l1 else 0),
        )

    async def run_batch(self, cases: list[CaseInput], concurrency: int | None = None) -> list[PipelineTrace]:
        limit = self.client.config.max_concurrency if concurrency is None else concurrency
        if limit < 1:
            raise ValueError("concurrency must be positive")
        permit = asyncio.Semaphore(limit)

        async def run(case):
            async with permit:
                return await self.run_case(case)

        return list(await asyncio.gather(*(run(case) for case in cases)))
