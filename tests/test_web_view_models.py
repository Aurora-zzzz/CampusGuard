import json

from app.config import ROOT
from app.web.view_models import dashboard, filter_cases, load_replays, model_info, project


def test_release_replay_fallback_and_coverage():
    rows, source = load_replays()
    assert source == "脱敏发布回放包"
    assert len(rows) == 12
    hybrid = [row for row in rows if row["batch"] == "v2_2_proxy_hybrid_gated"]
    assert len(hybrid) == 2
    assert {bool(row["retrieved_ids"]) for row in hybrid} == {False, True}
    assert {row["decision"]["disposition"] for row in rows} == {None, "L1", "L2", "L3", "L4"}
    assert any(row["l0"]["emergency_hit"] for row in rows)
    assert filter_cases(rows, split="heldout_wild")


def test_projection_excludes_sensitive_fields_even_when_model_echoes():
    trace = {"case_id": "test", "l0": {"normalized_text": "secret", "ocr_texts": ["secret"]},
             "stage1": {"brief_cue": "secret"}, "stage2": {"reasoning": "secret", "key_snippets": ["secret"]}}
    row = project(trace, batch="fixture", manifest={}, case={"text": "secret", "image_paths": ["secret"]})
    assert "secret" not in json.dumps(row)
    assert row["image_count"] == 1


def test_manifest_and_dashboard():
    info = model_info({"model": "fixture", "routing": {"l1_safe_cutoff": .10},
                       "node_max_tokens": {"stage1": 384}, "thinking_parameters": {"enable_thinking": False}})
    assert (info["model"], info["cutoff"], info["thinking_profile"]) == ("fixture", .10, "A")
    assert "Conditional-Go" in dashboard()["离线放量评审"]
    assert "binary_wild" in dashboard()["COLD 盲测集"]


def test_missing_artifacts(tmp_path):
    assert load_replays(root=tmp_path)[0] == []
    assert all(report is None for report in dashboard(tmp_path).values())
