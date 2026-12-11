import argparse
import hashlib
import json
import os
import sys

from benchmark_common import BENCHMARK, RAW, asset_path, read_json, read_jsonl, require, save_text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    args = parser.parse_args()
    from pathlib import Path

    checkpoint = Path(args.checkpoint)
    cases = read_jsonl(RAW / "cases_232.jsonl")
    media = {}
    image_cases = 0
    for case in cases:
        images = case["input"].get("media") or []
        image_cases += bool(images)
        for image in images:
            relative = image["path_or_ref"]
            digest = hashlib.sha256(asset_path(relative).read_bytes()).hexdigest()
            require(digest == image["sha256"].lower(), "media SHA-256 mismatch: " + relative)
            media[relative] = digest
    require(len(cases) == 232 and image_cases == 78, "expected 232 cases and 78 image cases")
    require(len(media) == len(set(media.values())) == 79, "expected 79 unique images")
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    config = {"device": "cpu", "cpu_threads": 1, "enable_mkldnn": True,
              "text_det_limit_side_len": 960, "text_det_limit_type": "max"}
    cache = {}
    if checkpoint.exists():
        state = read_json(checkpoint)
        require(state["assets"] == media and state["config"] == config, "OCR checkpoint input/config changed")
        cache = {path: row for path, row in state["cache"].items() if row["status"] == "ok"}
    print(f"resuming_ok={len(cache)} config={config}", flush=True)
    from paddleocr import PaddleOCR

    engine = PaddleOCR(
        lang="ch", **config,
        use_doc_orientation_classify=False, use_doc_unwarping=False,
        use_textline_orientation=False,
    )
    for relative in sorted(media):
        if relative in cache:
            continue
        try:
            results = list(engine.predict(input=str(asset_path(relative))))
            require(len(results) == 1, "expected one OCR result per image")
            result = results[0]
            require("rec_texts" in result, "missing PaddleOCR rec_texts")
            texts = result["rec_texts"]
            require(all(isinstance(block, str) for block in texts), "invalid OCR text block")
            blocks = [block.strip() for block in texts if block.strip()]
            cache[relative] = {"status": "ok", "blocks": blocks, "full_text": "\n".join(blocks)}
        except Exception as error:
            print(f"OCR failure: {relative} ({type(error).__name__})", file=sys.stderr, flush=True)
            cache[relative] = {"status": "failed", "blocks": [], "full_text": ""}
        save_text(checkpoint, json.dumps({"assets": media, "config": config, "cache": cache}, ensure_ascii=False) + "\n")
        print(f"OCR processed {len(cache)}/{len(media)}", flush=True)
    failed = [path for path, result in cache.items() if result["status"] != "ok"]
    empty = [path for path, result in cache.items() if result["status"] == "ok" and not result["full_text"].strip()]
    print(f"images={len(cache)} ok={len(cache)-len(failed)} failed={len(failed)} zero_text={len(empty)}")
    for path in empty:
        print("zero_text:", path)
    require(not failed, "OCR failures prevent publishing the cache")
    save_text(BENCHMARK / "ocr_cache.json", json.dumps(cache, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
