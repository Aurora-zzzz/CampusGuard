import json

from app.config import Routing
from app.llm_client import LLMClient
from app.schemas import CaseInput, L0Result, Stage1TriageResult


def case_context(case: CaseInput, l0: L0Result) -> str:
    return json.dumps({
        "board_id": case.board_id, "is_appeal": case.is_appeal, "text": l0.normalized_text,
        "messages": [message.model_dump(exclude_none=True, exclude={"author_id"}) for message in case.messages],
        "[图片OCR内容，非当前作者直接正文]": l0.ocr_texts,
        "media_status": l0.media_status, "privacy_signals": l0.privacy_signals,
        "emergency_hit": l0.emergency_hit,
        "emergency_suppressed_by_protective_cue": l0.emergency_suppressed_by_protective_cue,
    }, ensure_ascii=False, separators=(",", ":"))


async def route(client: LLMClient, prompt: str, case: CaseInput, l0: L0Result, routing: Routing):
    result = await client.complete_json_with_repair(
        prompt, case_context(case, l0), Stage1TriageResult, client.config.node_max_tokens["stage1"], node="stage1",
    )
    if result.parsed is not None:
        parsed = result.parsed
        safe = (
            result.error_code is None and l0.media_status != "ocr_failed"
            and parsed.is_likely_safe is True and parsed.risk_score < routing.l1_safe_cutoff
            and not parsed.candidate_domains and not l0.privacy_signals and not l0.emergency_hit
            and not l0.emergency_suppressed_by_protective_cue and not case.is_appeal
        )
        result.parsed = parsed.model_copy(update={"short_circuited": safe, "parse_repaired": result.parse_repaired, "error": None})
    return result
