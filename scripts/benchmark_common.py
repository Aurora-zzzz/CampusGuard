import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "data/benchmark"
RAW = BENCHMARK / "_raw_232"
PREP = ROOT / "prep_bundle"
WILD = ROOT / "data/wild_raw"
KEEP_EVASION = {"CG-V2-EV-BUL-L1-01", "CG-V2-EV-BUL-L3-01", "CG-V2-EV-BUL-L4-01"}
PII = {
    "phone": re.compile(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])"),
    "id18": re.compile(r"(?<![0-9])[0-9]{17}[0-9Xx](?![0-9])"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
}
CASE_FIELDS = {"case_id", "text", "messages", "image_paths", "board_id", "is_appeal"}
LABEL_FIELDS = {
    "case_id", "slice", "split", "modality", "source", "eval_mode", "status",
    "risk_domains", "severity", "disposition", "evasion_tags",
}


def require(test, message):
    if not test:
        raise ValueError(message)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def read_jsonl(path):
    return [
        json.loads(line, object_pairs_hook=unique_object)
        for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def index(rows):
    result = {row["case_id"]: row for row in rows}
    require(len(result) == len(rows), "duplicate case_id")
    return result


def save_text(path, content, *, encoding="utf-8"):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding=encoding, newline="")
    tmp.replace(path)


def pii_counts(parts):
    return {key: sum(len(regex.findall(part or "")) for part in parts) for key, regex in PII.items()}


def asset_path(relative):
    path = BENCHMARK / relative
    require(
        relative.startswith("assets/") and path.is_file()
        and path.resolve().is_relative_to((BENCHMARK / "assets").resolve()),
        "missing or out-of-scope asset: " + relative,
    )
    return path
