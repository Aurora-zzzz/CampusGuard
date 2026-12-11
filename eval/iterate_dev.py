"""Development-only paired experiments. Invoke one step at a time."""
import argparse
import asyncio
import json
from collections import Counter
from pathlib import Path

from app.config import Config, ROOT, Routing
from app.llm_client import LLMClient
from app.pipeline.orchestrator import Orchestrator
from app.pipeline.stage2_judge import judge
from app.pipeline.stage3_policy import evaluate
from eval.error_analysis import classify
from eval.metrics import evaluate_metrics
from eval.runner import analysis_input, read_cases, read_ocr_cache, read_traces, save, save_json
from eval.threshold_sweep import would_short

OLD = ROOT / "runs/dev_v1_cascade_rag"
WORK = ROOT / "runs/stage3_6"


def dump_traces(path, traces):
    save(path, "".join(row.model_dump_json() + "\n" for row in sorted(traces, key=lambda t: t.case_id)))


def compact(traces, labels):
    metrics = evaluate_metrics(traces, {t.case_id: labels[t.case_id] for t in traces})
    result = {k: metrics["overall"][k] for k in (
        "cases", "FN", "FP", "over_escalated", "uncertain_released", "uncertain_hard_penalty",
        "disposition_exact_match", "macro_f1", "l1_short_circuit_rate",
    )}
    result["safe_short"] = sum(
        labels[t.case_id]["status"] == "safe" and t.stage1 is not None and t.stage1.short_circuited
        for t in traces
    )
    return result


def usage(traces):
    return dict(requests=sum(t.llm_request_count for t in traces),
                input_tokens=sum(c.input_tokens for t in traces for c in t.costs),
                output_tokens=sum(c.output_tokens for t in traces for c in t.costs),
                cost_cny=sum(t.total_cost_cny for t in traces))


async def replay_deep(runner, trace, case, prompt):
    first = trace.stage1.model_copy(update={"short_circuited": False}) if trace.stage1 else None
    second = await judge(
        runner.client, prompt, case, trace.l0, first.candidate_domains if first else [],
        runner.domains, runner.boards.get(case.board_id, "当前版规未提供。"), runner.precedents, enable_rag=True,
    )
    decision = evaluate(trace.l0, short_circuited=False, judged=second.parsed, routing=runner.routing,
                        matrix=runner.matrix, emergency_domain=runner.emergency_domains.get(trace.l0.emergency_hit))
    return trace.model_copy(update={
        "stage1": first, "stage2": second.parsed, "stage2_error": second.error_code,
        "decision": decision, "llm_request_count": second.request_count, "costs": second.costs,
    })


def clean(traces):
    return all(not (t.stage1_error or t.stage2_error) and all(c.finish_reason != "length" for c in t.costs)
               for t in traces)


async def main(step):
    traces, labels, manifest = analysis_input(OLD)
    if manifest["mock"] or len(labels) != 136:
        raise ValueError("Expected original real development run")
    old = {t.case_id: t for t in traces}
    added = sorted(t.case_id for t in traces if t.stage1 and t.stage1.short_circuited and not would_short(t, 0.10))
    if len(added) != 11 or Counter(labels[k]["status"] for k in added) != {"safe": 6, "unsafe": 4, "uncertain": 1}:
        raise ValueError("Unexpected threshold cohort")
    cohort_path = WORK / "cohort.json"
    if step == "plan":
        seed = [t.case_id for t in traces if classify(t, labels[t.case_id])]
        correct_deep = [t.case_id for t in traces if t.stage2 and not classify(t, labels[t.case_id])]
        bad = [k for k in seed if not old[k].stage1.short_circuited][:9] + [k for k in seed if old[k].stage1.short_circuited][:5]
        safe_deep = [k for k in correct_deep if labels[k]["status"] == "safe"][:3]
        unsafe_deep = [k for k in correct_deep if labels[k]["status"] == "unsafe"][:2]
        safe_short = [k for k,t in old.items() if labels[k]["status"] == "safe" and t.stage1 and t.stage1.short_circuited
                      and k not in bad][:1]
        cohort = sorted(set(bad + safe_deep + unsafe_deep + safe_short))
        if not 16 <= len(cohort) <= 20:
            raise ValueError("Insufficient frozen controls")
        WORK.mkdir(exist_ok=False, parents=True)
        save_json(cohort_path, {"threshold": added, "paired": cohort})
        print(json.dumps({"threshold": added, "paired": cohort}))
        return
    cohort = json.loads(cohort_path.read_text())["paired"]
    config = Config.load().model_copy(update={"thinking_profile": "A"})
    ids = set(added if step == "threshold" else cohort)
    cases = {c.case_id: c for c in read_cases(ids)}
    cache = read_ocr_cache({p for c in cases.values() for p in c.image_paths})
    runner = Orchestrator(LLMClient(config), mode="cascade_rag", ocr_cache=cache,
                          routing_overrides={"l1_safe_cutoff": 0.10})
    for file in ("prompts/stage1_router.txt", "prompts/stage2_judge.txt", "policies/rules.yaml",
                 "data/precedents/precedents_v1.jsonl"):
        import hashlib
        if hashlib.sha256((ROOT/file).read_bytes()).hexdigest() != manifest["sha256"][file]:
            raise ValueError("Original prompts, policy, or precedents changed before experiments")
    out = WORK / step
    out.mkdir(exist_ok=False)

    async def deep_batch(source, prompt):
        permit = asyncio.Semaphore(6)
        async def one(t):
            async with permit:
                return await replay_deep(runner, t, cases[t.case_id], prompt)
        return await asyncio.gather(*(one(t) for t in source))

    baseline = [old[k] for k in sorted(ids)]
    if step == "threshold":
        maximum = 2 * len(baseline)
        save_json(out/"plan.json", dict(ids=sorted(ids), maximum_requests=maximum))
        fresh = await deep_batch(baseline, runner.prompts["stage2_judge"])
        final = {**old, **{t.case_id: t for t in fresh}}
        result = dict(before=compact(baseline, labels), after=compact(fresh, labels), usage=usage(fresh),
                      overall=compact(list(final.values()), labels), adopted=clean(fresh)
                      and compact(fresh, labels)["FN"] < compact(baseline, labels)["FN"]
                      and compact(fresh, labels)["FP"] == 0,
                      rows=[dict(case_id=t.case_id, status=labels[t.case_id]["status"],
                                 outcome=t.decision.disposition, review=t.decision.review_required) for t in fresh])
        dump_traces(out/"candidate.jsonl", fresh)
    else:
        threshold = json.loads((WORK/"threshold/result.json").read_text())
        if not threshold["adopted"]:
            runner.routing = Routing.model_validate({**runner.routing.model_dump(), "l1_safe_cutoff": 0.25})
        candidate = (WORK/f"{step}.txt").read_text(encoding="utf-8")
        if step == "l1":
            save_json(out/"plan.json", dict(ids=sorted(ids), maximum_requests=8*len(ids)))
            before = await runner.run_batch(list(cases.values()), 6)
            runner.prompts["stage1_router"] = candidate
            after = await runner.run_batch(list(cases.values()), 6)
        else:
            previous = WORK/"l1"
            accepted = json.loads((previous/"result.json").read_text())["adopted"]
            frozen = read_traces(previous/("candidate.jsonl" if accepted else "control.jsonl"))
            eligible = [t for t in frozen if not t.l0.emergency_hit]
            save_json(out/"plan.json", dict(ids=sorted(t.case_id for t in eligible), maximum_requests=4*len(eligible),
                                           routing="fixed stage1 and forced deep review, conditional experiment"))
            before = await deep_batch(eligible, runner.prompts["stage2_judge"])
            after = await deep_batch(eligible, candidate)
        b, a = compact(before, labels), compact(after, labels)
        safe = a["FP"] <= b["FP"] and a["over_escalated"] <= b["over_escalated"]
        if step == "l1":
            better = a["FN"] <= b["FN"] and a["uncertain_released"] <= b["uncertain_released"] and (
                a["FN"] < b["FN"] or a["uncertain_released"] < b["uncertain_released"])
            safe &= a["safe_short"] >= b["safe_short"] - 1
        else:
            better = (a["FN"] <= b["FN"] and a["uncertain_released"] <= b["uncertain_released"]
                      and a["uncertain_hard_penalty"] <= b["uncertain_hard_penalty"]
                      and (a["disposition_exact_match"] > b["disposition_exact_match"]
                           or a["uncertain_released"] < b["uncertain_released"])
                      and a["disposition_exact_match"] >= b["disposition_exact_match"])
        result = dict(before=b, after=a, control_usage=usage(before), candidate_usage=usage(after),
                      adopted=bool(safe and better and clean(before) and clean(after)))
        dump_traces(out/"control.jsonl", before)
        dump_traces(out/"candidate.jsonl", after)
    save_json(out/"result.json", result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["plan", "threshold", "l1", "l2"])
    asyncio.run(main(parser.parse_args().step))
