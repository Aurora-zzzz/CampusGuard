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


async def judge(
    client: LLMClient, prompt: str, case: CaseInput, l0: L0Result, candidate_domains,
    domain_rules: dict, board_rule: str, precedents: PrecedentStore, *, enable_rag: bool,
):
    domains = set(candidate_domains) or set(RiskDomain)
    query = "\n".join([l0.normalized_text, *(msg.text for msg in case.messages), *l0.ocr_texts])
    retrieved = precedents.retrieve(query, domains) if enable_rag else []
    system = prompt.format(
        board_rule=board_rule,
        active_domain_rules=domain_block(domain_rules, domains),
        precedents_block=json.dumps(retrieved, ensure_ascii=False, separators=(",", ":")) if enable_rag else "",
    )
    result = await client.complete_json_with_repair(
        system, case_context(case, l0), Stage2JudgeResult, client.config.node_max_tokens["stage2"], node="stage2",
    )
    if result.parsed is not None:
        result.parsed = result.parsed.model_copy(update={
            "retrieved_precedent_ids": [row["precedent_id"] for row in retrieved],
            "parse_repaired": result.parse_repaired, "error": None,
        })
    return result
