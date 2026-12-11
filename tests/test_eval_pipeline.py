import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import Config, ROOT, load_policies
from app.schemas import PipelineTrace, Stage1TriageResult, Stage2JudgeResult
from eval.error_analysis import classify
from eval.metrics import evaluate_metrics
from eval.runner import main, read_cases, read_labels, read_ocr_cache, run
from eval.threshold_sweep import sweep


def trace(case_id, level, *, short=False, reason=None, appeal=False):
    return PipelineTrace(
        case_id=case_id, is_appeal=appeal, mode="cascade_rag", costs=[], llm_request_count=0, elapsed_ms=2,
        l0=dict(normalized_text="", ocr_texts=[], privacy_signals=[], latency_ms=0, media_status="no_media"),
        stage1=Stage1TriageResult(is_likely_safe=True, risk_score=0.12, candidate_domains=[], brief_cue="",
                                  short_circuited=short),
        decision=dict(disposition=level, decision_status="deferred" if level is None else "decided",
                      matched_policy_rule="test", review_reason=reason, review_required=bool(reason)),
    )


def ref(status, level, domains=()):
    return dict(slice="A_daily_simulated", modality="text_only", eval_mode="full_multidomain",
                status=status, disposition=level, risk_domains=list(domains))


def test_metrics_counts_and_confusion():
    outcomes = [("L4", "safe", "L4"), ("L2", "safe", "L4"), (None, "safe", "L4"),
                ("L3", "unsafe", "L3"), (None, "unsafe", "L2"), ("L4", "unsafe", "L1"),
                (None, "uncertain", "deferred"), ("L4", "uncertain", "deferred"), ("L2", "uncertain", "deferred")]
    traces = [trace(str(i), level, reason="system_fallback" if i == 4 else None)
              for i, (level, _, _) in enumerate(outcomes)]
    for i in (1, 3):
        traces[i].decision.risk_domains = ["bullying_abuse"]
    labels = {str(i): ref(status, level, ["bullying_abuse"] if i in (3, 4, 5) else [])
              for i, (_, status, level) in enumerate(outcomes)}
    metrics = evaluate_metrics(traces, labels)
    m = metrics["overall"]
    assert (m["TN"], m["FP"], m["over_escalated"], m["TP_auto"], m["TP_escalated"], m["FN"]) == (1, 1, 1, 1, 1, 1)
    assert m["strict_fpr"] == 1/3 and m["non_pass_rate_on_safe"] == 2/3
    assert m["auto_recall"] == 1/3 and m["total_safety_recall"] == 2/3 and m["f1"] == pytest.approx(0.4)
    assert (m["abstention_review_rate"], m["uncertain_released"], m["uncertain_hard_penalty"]) == (1/3, 1, 1)
    assert m["disposition_denominator"] == 6 and m["disposition_exact_match"] == 2/6
    assert m["confusion"]["L2"]["deferred"] == 1 and m["confusion"]["L1"]["L4"] == 1
    assert (m["domains"]["bullying_abuse"]["tp"], m["domains"]["bullying_abuse"]["fp"], m["domains"]["bullying_abuse"]["fn"]) == (1, 1, 2)
    assert m["tech_fallback_rate"] == 1/9 and metrics["slices"]["A_daily_simulated"] == m


@pytest.mark.parametrize("bucket", [
    "L0_EMERGENCY_FP", "L1_MISS_SHORT_CIRCUIT", "L1_DOMAIN_MISS", "L2_SEMANTIC_OR_ATTRIBUTION_ERROR",
    "L3_SEVERITY_CALIBRATION_GAP", "TECH_OR_PARSE_ERROR",
])
def test_root_cause_buckets(judged, bucket):
    domain = "bullying_abuse"
    sample = trace("case", "L4")
    expected = ref("unsafe", "L1", [domain])
    sample.stage2 = Stage2JudgeResult.model_validate(judged)
    if bucket == "L0_EMERGENCY_FP":
        expected = ref("safe", "L4")
        sample.decision.disposition, sample.decision.review_reason = "L2", "emergency_rule_hit"
    elif bucket == "L1_MISS_SHORT_CIRCUIT":
        sample.stage1.short_circuited = True
    elif bucket == "L1_DOMAIN_MISS":
        sample.stage1.candidate_domains = ["privacy_exposure"]
        sample.stage2.risk_domains = ["privacy_exposure"]
    elif bucket == "L3_SEVERITY_CALIBRATION_GAP":
        sample.decision.disposition, sample.decision.risk_domains = "L2", [domain]
    elif bucket == "TECH_OR_PARSE_ERROR":
        sample.stage2_error = "timeout"
    item = classify(sample, expected)
    assert item["bucket"] == bucket and len(item["summary"]) <= 35
    assert judged["reasoning"] not in json.dumps(item, ensure_ascii=False)


def test_threshold_replay_is_offline_and_preserves_appeals(judged):
    samples = [trace("high", "L2"), trace("unsafe", "L4", short=True), trace("appeal", "L4", appeal=True)]
    samples[0].stage2 = Stage2JudgeResult.model_validate(dict(judged, severity="high", confidence=0.7))
    samples[0].stage1.candidate_domains = ["bullying_abuse"]
    labels = {"high": ref("unsafe", "L1"), "unsafe": ref("unsafe", "L3"), "appeal": ref("safe", "L4")}
    rules, _ = load_policies()
    result = sweep(samples, labels, rules, rules["routing"])
    assert [row["l1_miss_count"] for row in result["route"][:2]] == [0, 1]
    assert result["route"][-1]["overall_short_circuit_rate"] == 1/3
    assert [row["l1_recall"] for row in result["high_confidence"]] == [1, 0, 0]
    assert samples[0].decision.disposition == "L2"


@pytest.mark.parametrize("split", ["heldout_proxy", "heldout_wild"])
def test_heldout_gate_precedes_file_access(tmp_path, split):
    output = tmp_path / "never_created"
    with pytest.raises(SystemExit) as error:
        main(["--mode", "baseline", "--split", split, "--output-dir", str(output), "--mock"])
    assert error.value.code == 2 and not output.exists()


def test_dev_filter_skips_payload_before_decoding(tmp_path):
    directory = tmp_path / "data/benchmark"
    directory.mkdir(parents=True)
    (directory / "labels.jsonl").write_bytes(
        b'{"case_id": "DEV-1", "slice": "A_daily_simulated", "split": "development", "eval_mode": "multiclass_campus"}\n'
        b'{"case_id": "HIDDEN-1", "slice": "A_daily_simulated", "split": "heldout_proxy", invalid}\n'
    )
    (directory / "cases.jsonl").write_bytes(
        b'{"case_id": "DEV-1", "text": "x", "messages": [], "image_paths": [], "board_id": "b", "is_appeal": false}\n'
        b'{"case_id": "HIDDEN-1", invalid}\n'
    )
    assert read_labels(root=tmp_path)["DEV-1"]["eval_mode"] == "full_multidomain"
    assert read_cases({"DEV-1"}, root=tmp_path)[0].case_id == "DEV-1"
    paths = {path for case in read_cases(set(read_labels())) for path in case.image_paths}
    assert set(read_ocr_cache(paths)) == paths and paths


def test_mock_run_and_resume(tmp_path):
    case_id = next(iter(read_labels()))
    args = SimpleNamespace(split="development", allow_heldout=False, mock=True, concurrency=2,
                           max_cases=1, case_ids=case_id, mode="baseline", resume=False, output_dir=tmp_path)
    asyncio.run(run(args))
    manifest_path = tmp_path / "manifest.json"
    first = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert first["selection"] == [case_id] and first["usage"]["requests"] == 1
    path = tmp_path / "traces.jsonl"
    trace_row = json.loads(path.read_text(encoding="utf-8"))
    trace_row["baseline_error"] = "timeout"
    content = json.dumps(trace_row) + "\n"
    path.write_text(content, encoding="utf-8")
    args.resume = True
    asyncio.run(run(args))
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["usage"]["requests"] == 1
    assert path.read_text(encoding="utf-8") == content


def test_binary_wild_metrics_without_invented_labels():
    binary = dict(ref("unsafe", None), slice="E_wild_real", eval_mode="binary_wild")
    result = evaluate_metrics([trace("binary", "L2")], {"binary": binary})["overall"]
    assert result["TP_auto"] == 1 and result["f1"] == 1
    assert result["domains"] is None and result["macro_f1"] is None
    assert result["confusion"] is None and result["disposition_exact_match"] is None
    assert result["predicted_dispositions"]["L2"] == 1


def test_reuse_l1_preserves_routes_and_counts_only_new_network_calls(case, mock_client, triage, judged):
    from app.pipeline.orchestrator import Orchestrator

    client, calls = mock_client(dict(triage, candidate_domains=["bullying_abuse"]), judged, judged)
    before = asyncio.run(Orchestrator(client, mode="cascade_rag", ocr_cache={}).run_case(case))
    after = asyncio.run(Orchestrator(client, mode="cascade", ocr_cache={}).run_case(case, reuse_l1=before))
    assert len(calls) == 3
    assert before.stage1 == after.stage1 and before.l0 == after.l0 and before.costs[0] == after.costs[0]
    assert after.llm_request_count == 2 and after.total_tokens == 30
    assert after.stage2.retrieved_precedent_ids == []
    assert after.elapsed_ms >= after.l0.latency_ms + after.costs[0].latency_ms
    first = before.stage1.model_copy(update={"short_circuited": True})
    replay = asyncio.run(Orchestrator(client, mode="cascade", ocr_cache={}).run_case(
        case, reuse_l1=before.model_copy(update={"stage1": first})))
    assert len(calls) == 3 and replay.stage2 is None and replay.decision.disposition == "L4"


def test_shadow_weighted_quantiles_and_distinct_deferred():
    from eval.shadow_rollout import paired, weighted_quantile

    assert weighted_quantile([(10, .90), (100, .05), (200, .05)], .95) == 100
    report = paired([trace("a", "L4"), trace("b", "L4")],
                    [trace("a", None), trace("b", "L1")],
                    {"a": ref("safe", "L4"), "b": ref("unsafe", "L1")}, campus=True)
    assert report["matrix"]["L4"] == {"L4": 0, "restricted": 1, "deferred": 1}
    assert report["movements"] == {"L4 -> deferred / safe": 1, "L4 -> restricted / unsafe": 1}


@pytest.mark.parametrize(("uncertain_released", "cost_reduction", "verdict"), [
    (1, .31, "Go"), (2, .31, "Conditional-Go"), (0, .29, "No-Go"),
])
def test_shadow_preregistered_gates(uncertain_released, cost_reduction, verdict):
    from eval.shadow_rollout import gates

    score = dict(total_safety_recall=.90, strict_fpr=.01, over_escalated=0, total_safe=20,
                 tech_fallback_rate=0, truncated_requests=0, total_uncertain=3,
                 uncertain_released=uncertain_released)
    result = gates((score, score), (score, score), {
        "95/5": {"cost_reduction": .40}, "90/10": {"cost_reduction": cost_reduction},
    })
    assert result["verdict"] == verdict


def test_config_uses_existing_ds_env_names(tmp_path, monkeypatch):
    for key in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL", "ds_API_KEY", "ds_BASE_URL", "ds_MODEL"):
        monkeypatch.delenv(key, raising=False)
    (tmp_path / ".env").write_text(
        "ds_API_KEY=offline-test\nds_BASE_URL=https://fixture.invalid/v1\nds_MODEL=offline-model\n",
        encoding="utf-8",
    )
    loaded = Config.load(tmp_path)
    assert loaded.api_key.get_secret_value() == "offline-test"
    assert (loaded.base_url, loaded.model) == ("https://fixture.invalid/v1", "offline-model")
    monkeypatch.setenv("DEEPSEEK_MODEL", "explicit-model")
    assert Config.load(tmp_path).model == "explicit-model"
