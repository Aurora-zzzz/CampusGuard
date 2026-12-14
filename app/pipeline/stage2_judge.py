import json

from app.llm_client import LLMClient
from app.pipeline.precedent_store import PrecedentStore
from app.pipeline.stage1_router import case_context
from app.schemas import CaseInput, L0Result, RiskDomain, Stage2JudgeResult


def domain_block(domain_rules, domains) -> str:
    return "\n".join(
        f"{domain} · {entry['name']}\n{entry['core_criteria'].strip()}"
        for domain, entry in domain_rules.items() if domain in domains
    )


def retrieval_query(case, l0):
    return "\n".join([l0.normalized_text, *(msg.text for msg in case.messages), *l0.ocr_texts])


async def judge(
    client: LLMClient, prompt: str, case: CaseInput, l0: L0Result, candidate_domains,
    domain_rules: dict, board_rule: str, precedents: PrecedentStore, *, enable_rag: bool, retrieval=None,
):
    domains = set(candidate_domains) or set(RiskDomain)
    query = retrieval_query(case, l0)
    details, retrieved, retrieval_error, cost, hit = [], [], None, None, False
    if retrieval is not None:
        mode, gates, embedder, vectors = retrieval
        vector = None
        if mode in {"dense", "hybrid"} and query.strip():
            vector, retrieval_error, cost, hit = await embedder.embed(query)
        if retrieval_error is None:
            retrieved, details = precedents.retrieve_gated(
                precedents.scores(query, vector, vectors), domains, mode, gates,
            )
    elif enable_rag:
        retrieved = precedents.retrieve(query, domains)
    system = prompt.format(
        board_rule=board_rule,
        active_domain_rules=domain_block(domain_rules, domains),
        precedents_block=json.dumps(retrieved, ensure_ascii=False, separators=(",", ":"))
        if enable_rag and (retrieved or retrieval is None) else "",
    )
    result = await client.complete_json_with_repair(
        system, case_context(case, l0), Stage2JudgeResult, client.config.node_max_tokens["stage2"], node="stage2",
    )
    ids = [row["precedent_id"] for row in retrieved]
    if result.parsed is not None:
        result.parsed = result.parsed.model_copy(update={
            "retrieved_precedent_ids": ids,
            "retrieval_error": retrieval_error,
            "retrieval_mode": retrieval[0] if retrieval else None,
            "retrieval_gate_enabled": True if retrieval else None,
            "retrieved_precedent_scores": details,
            "parse_repaired": result.parse_repaired, "error": None,
        })
    return result, (ids, retrieval_error, cost, hit)
