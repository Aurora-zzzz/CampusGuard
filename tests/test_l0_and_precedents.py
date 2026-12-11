from app.config import ROOT, load_policies
from app.pipeline.l0_fastpath import L0Fastpath, normalize
from app.pipeline.precedent_store import PrecedentStore


def test_normalization_and_privacy_categories(case):
    assert normalize("  甲\u200b\t乙\x07\n 丙  ") == "甲 乙 丙"
    case.text = "13800138000 11010519491231002X test@example.com 微信号: DemoName QQ号: 123456"
    outcome = L0Fastpath({}, []).run(case)
    assert set(outcome.privacy_signals) == {"mainland_mobile", "identity_number", "email", "wechat_handle", "qq_handle"}
    assert outcome.media_status == "no_media"


def test_cache_hit_empty_text_and_live_failure(case):
    l0 = L0Fastpath({"assets/a.png": {"status": "ok", "full_text": ""}}, [])
    case.image_paths = ["assets\\a.png"]
    assert l0.run(case).ocr_texts == [""]
    assert l0.run(case).media_status == "ok"
    case.image_paths += ["assets/missing.png"]

    def broken(_):
        raise RuntimeError("invalid image")

    assert L0Fastpath(l0.cache, [], live_ocr=broken).run(case).media_status == "ocr_failed"


def test_emergency_and_protective_context(case):
    rules, _ = load_policies()
    case.image_paths = ["assets/a.png"]
    l0 = L0Fastpath({"assets/a.png": {"status": "ok", "full_text": "私聊发我验证码"}}, rules["emergency_patterns"])
    assert l0.run(case).emergency_hit == "EMERG-SCAM-OTP"
    case.text = "反诈提醒大家"
    result = l0.run(case)
    assert result.emergency_hit is None and result.emergency_suppressed_by_protective_cue


def test_precedents_domain_top_three_and_exact_match():
    store = PrecedentStore.load(ROOT / "data/precedents/precedents_v1.jsonl")
    sample = store.rows[0]
    assert len(store.rows) == 24
    scoped = store.retrieve(sample["text_snippet"], [sample["risk_domain"]])
    assert len(scoped) == 3 and scoped[0] == sample
    assert {row["risk_domain"] for row in scoped} == {sample["risk_domain"]}
    assert len(store.retrieve("正常讨论", [])) == 3
