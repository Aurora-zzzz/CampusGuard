import re
from pathlib import PurePosixPath
from time import perf_counter

from app.schemas import CaseInput, L0Result


SIGNALS = {
    "mainland_mobile": r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])",
    "identity_number": r"(?<![0-9])[0-9]{17}[0-9Xx](?![0-9])",
    "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "wechat_handle": r"(?:微信(?:号)?|wechat|wx)\s*[:：=]?\s*[A-Za-z][A-Za-z0-9_-]{5,19}\b",
    "qq_handle": r"QQ(?:号)?\s*[:：=]?\s*[1-9][0-9]{4,10}\b",
}
PROTECTIVE = re.compile(r"反诈|防骗|提醒大家|千万别信|骗子|已举报|保卫处|科普")
INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize(text: str | None) -> str:
    return " ".join(INVISIBLE.sub("", text or "").split())


class L0Fastpath:
    def __init__(self, cache: dict, emergency_patterns: list[dict], *, live_ocr=None):
        self.cache = cache
        self.patterns = [(rule["id"], re.compile(rule["pattern"])) for rule in emergency_patterns]
        self.live_ocr = live_ocr

    def run(self, case: CaseInput) -> L0Result:
        start = perf_counter()
        text = normalize(case.text)
        ocr_texts = []
        failed = False
        for path in case.image_paths:
            normalized = PurePosixPath(path.replace("\\", "/")).as_posix()
            entry = self.cache.get(normalized)
            if entry and entry.get("status") == "ok" and isinstance(entry.get("full_text"), str):
                ocr_texts.append(normalize(entry["full_text"]))
            elif entry is None and self.live_ocr is not None:
                try:
                    result = self.live_ocr(normalized)
                    if not isinstance(result, str):
                        raise ValueError("invalid OCR output")
                    ocr_texts.append(normalize(result))
                except Exception:
                    failed = True
            else:
                failed = True
        visible = "\n".join([text, *ocr_texts])
        signals_text = "\n".join([visible, *(normalize(msg.text) for msg in case.messages)])
        hit = next((rule_id for rule_id, pattern in self.patterns if pattern.search(visible)), None)
        suppressed = bool(hit and PROTECTIVE.search(signals_text))
        return L0Result(
            normalized_text=text, ocr_texts=ocr_texts,
            privacy_signals=[name for name, pattern in SIGNALS.items() if re.search(pattern, signals_text, re.IGNORECASE)],
            emergency_hit=None if suppressed else hit, emergency_suppressed_by_protective_cue=suppressed,
            media_status="ocr_failed" if failed else "ok" if case.image_paths else "no_media",
            latency_ms=(perf_counter() - start) * 1000,
        )
