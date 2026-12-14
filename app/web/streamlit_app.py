"""Local CampusGuard replay and governance demo."""
import asyncio
import sys
import time
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.config import Config, ROOT, load_policies
from app.llm_client import LLMClient
from app.pipeline.orchestrator import Orchestrator
from app.schemas import CaseInput
from app.web.view_models import dashboard, filter_cases, load_replays, project, read, replay_options


LEVELS = {"L1": "预删暂扣", "L2": "限制展示", "L3": "折叠提醒", "L4": "放行", "deferred": "待审"}


def choice(label, rows, key, *, state_key):
    values = sorted({(row["decision"].get("disposition") or "deferred") if key == "disposition" else row.get(key)
                     for row in rows} - {None})
    return st.selectbox(label, [None, *values], format_func=lambda value: value or "全部", key=state_key)


def show_review(row, masked, rules, boards):
    action = row["decision"]["disposition"] or "deferred"
    st.subheader(f"{action} · {LEVELS[action]}")
    st.caption("离线存档的历史处置或当前模拟建议，界面不执行处罚。")
    a, b, c = st.columns(3)
    history = row["batch"] != "online"
    elapsed = row.get("historical_latency_ms")
    a.metric("历史实测延迟" if history else "本次耗时", f"{elapsed:.0f} ms" if elapsed is not None else "N/A")
    b.metric("历史 Token" if history else "本次 Token", row.get("total_tokens") or 0)
    cost = row.get("total_cost_cny")
    c.metric("历史估算 API 费用" if history else "本次估算 API 费用", f"¥{(cost or 0):.6f}")
    inputs, flow = st.columns([1, 2])
    with inputs:
        st.subheader("输入")
        st.write(f"模态 {row.get('modality') or '未知'} · 图片 {row['image_count']} 张")
        st.write(f"版块 {row.get('board_id') or '未知'} · {'申诉' if row.get('is_appeal') else '普通帖子'}")
        st.markdown("**脱敏摘要**")
        st.text(row.get("summary") or "此条未收录人工摘要，可查看结构化节点。")
        private = row.get("private")
        if not masked and private:
            st.warning("原始视图可能包含敏感内容，仅建议私下使用。")
            st.text(private.get("text") or "无正文")
            st.json(private.get("messages") or [], expanded=False)
            for item in private.get("image_paths", []):
                domain = (ROOT / "data/benchmark/assets").resolve()
                image = (ROOT / "data/benchmark" / item).resolve()
                if image.is_relative_to(domain) and image.is_file():
                    st.image(str(image))
            for text in private.get("ocr") or []:
                st.text(text)
        elif not masked:
            st.info("发布版回放包仅保存脱敏结构。")
    with flow:
        for label, node in (("L0 确定性预处理", "l0"), ("L1 PA 轻量预筛", "stage1"),
                            ("L2 PRA 上下文深审", "stage2"), ("L3 确定性策略引擎", "decision")):
            if node == "stage2" and row.get("mode") == "baseline":
                label, node = "Baseline 单次审核", "baseline"
            with st.expander(label, expanded=node == "decision"):
                if row.get(node) is None:
                    st.caption(row["errors"].get(f"{node}_error", "路径未执行。"))
                else:
                    st.json(row[node])
                if node == "stage2" and row.get("retrieval_gate_applied"):
                    retrieval_error = row["errors"].get("retrieval_error")
                    if retrieval_error:
                        st.warning(f"Embedding 检索故障 · {retrieval_error} · 已回退零样本")
                    elif not row.get("retrieved_ids"):
                        st.caption("门控 0 命中 · 已回退零样本")
                if node in ("stage2", "baseline") and row.get(node):
                    st.caption("版规和域规则据冻结配置重建。" if history else "版规和域规则据当前配置重建。")
                    st.write(boards.get(row.get("board_id"), "无该版块规则"))
                    chosen = (row.get("stage1") or {}).get("candidate_domains") or list(rules["domain_rules"])
                    for key in chosen:
                        if key in rules["domain_rules"]:
                            spec = rules["domain_rules"][key]
                            st.markdown(f"**{spec['name']}**")
                            st.markdown(spec["core_criteria"])
                    st.caption("实际检索判例 ID 见节点字段 retrieved_precedent_ids。")
                    if not masked and private:
                        st.text(private.get("reasoning") or "无模型理由")
        with st.expander("逐节点用量和终止状态"):
            if row["costs"]:
                st.dataframe(row["costs"], use_container_width=True)
            else:
                st.info("本案例没有模型请求。")


def replay(masked, rules, boards):
    batches = replay_options()
    batch = st.selectbox("回放批次", [*batches, None], format_func=lambda item: item or "脱敏发布回放包")
    rows, source = load_replays(batch, reveal=not masked)
    st.caption(f"{source} · 0 新增模型请求、¥0 新增 API 费用")
    cols = st.columns(5)
    filters = {}
    for col, label, key in zip(cols, ("数据划分", "切片", "模态", "处置", "分歧归因"),
                              ("split", "slice", "modality", "disposition", "bucket")):
        with col:
            filters[key] = choice(label, rows, key, state_key=f"filter_{key}")
    selected = filter_cases(rows, **filters)
    if not selected:
        st.info("当前筛选没有回放。调整筛选或检查回放包。")
        return
    idx = st.selectbox("案例", range(len(selected)), format_func=lambda i: (
        f"{selected[i]['case_id']} · {selected[i]['batch']} · {selected[i].get('summary') or selected[i].get('modality') or '历史案例'}"))
    row = selected[idx]
    st.sidebar.markdown("**历史 manifest 配置**")
    st.sidebar.json(row["config"], expanded=True)
    show_review(row, masked, rules, boards)


def online(masked, rules, boards):
    config = Config.load()
    st.sidebar.markdown("**当前在线配置**")
    parameters = dict(model=config.model, routing=rules["routing"], thinking_parameters=config.thinking_parameters,
                      thinking_profile=config.thinking_profile, node_max_tokens=config.node_max_tokens)
    st.sidebar.json(parameters, expanded=True)
    st.info("在线体验会将你提交的文本发送至当前配置的模型端点，并可能产生费用。")
    with st.form("live_review"):
        text = st.text_area("输入用于演示的非敏感文本")
        board = st.selectbox("版块", list(boards))
        appeal = st.checkbox("申诉件")
        mode = st.selectbox("审核模式", ("cascade_rag", "cascade", "baseline"))
        submitted = st.form_submit_button("发送审核")
    if submitted:
        if not config.api_key.get_secret_value():
            st.warning("请先在本地配置模型凭证。")
        elif not text.strip():
            st.warning("请输入文本。")
        else:
            try:
                case = CaseInput(case_id=f"DEMO-{time.time_ns()}", text=text, messages=[], image_paths=[],
                                 board_id=board, is_appeal=appeal)
                runner = Orchestrator(LLMClient(config), mode=mode, ocr_cache={})
                trace = asyncio.run(runner.run_case(case)).model_dump(mode="json")
                row = project(trace, batch="online", manifest=parameters, case=case.model_dump(mode="json"),
                              meta={"modality": "text_only"}, summary="用户提交的即时模拟审核。")
                if not masked:
                    row["private"] = dict(text=text, reasoning=(trace.get("stage2") or trace.get("baseline") or {}).get("reasoning"))
                show_review(row, masked, rules, boards)
            except Exception:
                st.error("审核请求未完成，请检查配置或稍后重试。")


def governance():
    st.caption("校园代理回归与 COLD 攻击/冒犯二分类采用不同参考口径。")
    pages = dashboard()
    title = st.selectbox("报告", list(pages), index=4)
    if pages[title]:
        st.markdown(pages[title])
    else:
        st.info("该报告未随当前副本提供。")
    if title == "离线放量评审":
        audit = read(ROOT / "reports/stage4_shadow_launch_readiness.json", {})
        assessment = audit.get("assessment")
        if assessment:
            st.subheader("预注册闸门")
            st.metric("离线结论", assessment["verdict"])
            for key, passed in assessment["checks"].items():
                st.write(("通过" if passed else "未通过") + f" · {key}")


def main():
    st.set_page_config(page_title="CampusGuard v2.1", layout="wide")
    st.title("CampusGuard · 审核演示台")
    rules, boards = load_policies()
    modes = ("离线 Trace 回放", "在线实时体验")
    mode = st.sidebar.radio("演示模式", modes)
    masked = st.sidebar.checkbox("投屏脱敏模式", value=True)
    st.sidebar.caption("冻结配置 · freeze-v2.1-before-heldout")
    st.sidebar.write(f"{len(boards)} 个版块 · {len(rules['domain_rules'])} 个风险域")
    with (ROOT / "data/precedents/precedents_v1.jsonl").open(encoding="utf-8") as stream:
        st.sidebar.write(f"冻结判例 {sum(bool(line.strip()) for line in stream)} 条")
    inspector, results = st.tabs(["四层审核流水线透视", "评测看板与放量治理"])
    with inspector:
        if mode == modes[0]:
            replay(masked, rules, boards)
        else:
            online(masked, rules, boards)
    with results:
        governance()


if __name__ == "__main__":
    main()
