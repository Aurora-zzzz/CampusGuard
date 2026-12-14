"""Add two reviewed structural projections to the release replay bundle."""
from pathlib import Path

from app.web.view_models import project, read
from eval.runner import ROOT, analysis_input, read_cases, save_json


def main():
    path = ROOT / "app/web/demo_replay_bundle.json"
    bundle = read(path)
    batch = "v2_2_proxy_hybrid_gated"
    traces, labels, manifest = analysis_input(
        ROOT / "runs" / batch, split="heldout_proxy", allow_heldout=True,
    )
    selected = {}
    for trace in traces:
        if trace.stage2 is None or not trace.retrieval_gate_applied or trace.retrieval_error:
            continue
        selected.setdefault(bool(trace.retrieved_ids), trace)
    if set(selected) != {False, True}:
        raise ValueError("Hybrid evidence must include a hit and a clean zero-hit")
    cases = {case.case_id: case.model_dump(mode="json") for case in read_cases({t.case_id for t in selected.values()})}
    existing = [row for row in bundle["cases"] if row["batch"] != batch]
    for hit, trace in selected.items():
        ref = labels[trace.case_id]
        existing.append(project(
            trace.model_dump(mode="json"), batch=batch, manifest=manifest,
            case=cases[trace.case_id], meta=dict(slice=ref["slice"], modality=ref["modality"]),
            summary="Hybrid 门控命中判例后执行深审" if hit else "Hybrid 未命中门控，按零样本深审",
        ))
    bundle["cases"] = existing
    save_json(path, bundle)


if __name__ == "__main__":
    main()
