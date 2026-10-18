"""Streamlit Dashboard：python -m streamlit run app.py

側邊欄分成三區：公開資料參考值／使用者輸入值／情境假設值，參數改動後圖表即時更新。
（此檔案在撰寫環境中因無法安裝 streamlit/plotly 而未實際執行，首次使用請先 pip install -r requirements.txt）
"""
import dataclasses

import numpy as np
import pandas as pd
import streamlit as st

from retirement_sim import (Params, SCENARIOS, compare_scenarios, monte_carlo, sensitivity,
                            required_reserve, simulate_deterministic, bli_old_age_annuity)
from retirement_sim.params import PARAM_META, PUBLIC, USER, ASSUMPTION, SOURCE_LABELS
from retirement_sim import plots

st.set_page_config(page_title="退休現金流壓力測試", layout="wide")
st.title("永豐全齡安心生態圈｜模擬 A：退休現金流壓力測試")
st.caption("目的不是證明方案一定成功，而是找出『可行條件』與『失敗條件』。"
           "租金 32,000／月費 25,000 為提案示範值，非已驗證市場行情。金額為入住日名目幣值。")

defaults = Params()
meta = {n: (label, unit, st_, note) for n, label, unit, st_, note in PARAM_META}
vals: dict = {}

PCT = {"rent_growth", "other_income_growth", "facility_growth", "care_growth", "inflation",
       "trust_fee_rate_annual", "mgmt_fee_rate", "mc_rent_growth_sd", "mc_facility_growth_sd",
       "mc_care_growth_sd", "mc_inflation_sd"}


def widget(name):
    label, unit, _, note = meta[name]
    d = getattr(defaults, name)
    help_ = f"{note}｜單位：{unit}"
    if name == "trust_fee_mode":
        return st.selectbox(label, ["fixed", "rate"], index=0 if d == "fixed" else 1, help=help_)
    if isinstance(d, bool):
        return st.checkbox(label, value=d, help=help_)
    if name in PCT:
        return st.number_input(label + "（%）", value=float(d) * 100, step=0.1, format="%.2f", help=help_) / 100
    if isinstance(d, int):
        return int(st.number_input(label, value=int(d), step=1, help=help_))
    step = 1_000.0 if abs(d) >= 5_000 else (0.5 if name.startswith(("vacancy", "major_repair_interval")) else 100.0)
    return st.number_input(label, value=float(d), step=step, help=help_)


st.sidebar.header("參數")
for st_key, title in ((USER, "🟩 使用者輸入值"), (PUBLIC, "🟦 公開資料參考值（請自行查詢後填入）"),
                      (ASSUMPTION, "🟧 情境假設值（待合作機構驗證）")):
    with st.sidebar.expander(title, expanded=(st_key != ASSUMPTION)):
        for n, *_ in PARAM_META:
            if meta[n][2] == st_key:
                vals[n] = widget(n)

with st.sidebar.expander("勞保老年年金試算（公式取自勞保局）"):
    sal = st.number_input("最高 60 個月平均投保薪資", value=45_800, step=100)
    yrs = st.number_input("保險年資（年）", value=30.0, step=1.0)
    off = st.slider("展延(+)/提前(−) 年數", -5, 5, 0)
    try:
        st.write(f"試算月領：**{bli_old_age_annuity(sal, yrs, off):,.0f} 元**（僅供參考，以勞保局核定為準）")
        st.caption("需要時請把結果手動填入『每月其他退休收入』。")
    except ValueError as e:
        st.warning(str(e))

try:
    base = Params(**vals)
    base.validate()
except Exception as e:  # noqa: BLE001
    st.error(f"參數有誤：{e}")
    st.stop()

# ---- 情境（可檢視/修改）----
with st.expander("四種情境的設定與理由（可修改覆寫值）", expanded=False):
    scen_over = {}
    for k, sc in SCENARIOS.items():
        st.markdown(f"**{sc.name}** — {sc.rationale}")
        txt = st.text_area(f"{sc.name} 覆寫參數 (JSON)", value=str(sc.overrides).replace("'", '"')
                           .replace("False", "false").replace("True", "true"), key=f"ov_{k}", height=80)
        try:
            import json
            scen_over[k] = dataclasses.replace(sc, overrides=json.loads(txt))
        except Exception:  # noqa: BLE001
            st.warning(f"{sc.name} 的 JSON 格式有誤，改用預設設定")
            scen_over[k] = sc

tab1, tab2, tab3, tab4 = st.tabs(["情境比較", "單一情境現金流", "Monte Carlo（假設情境模擬）", "敏感度"])

table, dfs = compare_scenarios(base, scen_over)
names = {k: s.name for k, s in scen_over.items()}

with tab1:
    st.subheader("不同情境的可行性")
    st.dataframe(table.drop(columns="key").style.format(
        {c: "{:,.0f}" for c in table.columns if c not in ("情境", "key", "資金耗盡年齡", "首次負現金流年齡", "備用金開始動用年齡")}),
        use_container_width=True)
    c1, c2 = st.columns(2)
    c1.plotly_chart(plots.depletion_age_chart(table, base.move_in_age, base.end_age), use_container_width=True)
    c2.plotly_chart(plots.shortfall_vs_remaining_chart(table), use_container_width=True)
    st.plotly_chart(plots.reserve_chart(dfs, names), use_container_width=True)
    st.info("若『資金耗盡年齡』顯示「模擬期間內未耗盡」，代表備用金在模擬終點前沒有用完，不代表永遠不會耗盡。")

with tab2:
    key = st.selectbox("情境", list(scen_over), format_func=lambda k: names[k])
    df = dfs[key]
    st.plotly_chart(plots.cashflow_chart(df, f"每月現金流：{names[key]}"), use_container_width=True)
    st.line_chart(df.set_index("age")[["reserve_balance", "cumulative_shortfall"]])
    m1, m2, m3 = st.columns(3)
    s = simulate_deterministic(scen_over[key].build(base))[1]
    m1.metric("首次負現金流", "無" if s["first_negative_cashflow_age"] is None else f"{s['first_negative_cashflow_age']:.1f} 歲")
    m2.metric("備用金開始動用", "無" if s["reserve_first_used_age"] is None else f"{s['reserve_first_used_age']:.1f} 歲")
    m3.metric("資金耗盡", s["depletion_label"])
    with st.expander("逐月明細"):
        st.dataframe(df, use_container_width=True)
        st.download_button("下載逐月 CSV", df.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"monthly_{key}.csv")

with tab3:
    st.warning("以下為『假設情境模擬』：分布是明確標示的假設，不是歷史估計，結果不代表真實發生機率。")
    col = st.columns(3)
    mkey = col[0].selectbox("情境", list(scen_over), format_func=lambda k: names[k], key="mc_s")
    n = col[1].slider("路徑數", 200, 10_000, 2_000, step=200)
    seed = col[2].number_input("隨機種子", value=42, step=1)
    mp = scen_over[mkey].build(base)
    mc = monte_carlo(mp, n=n, seed=int(seed))
    sm = mc["summary"]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("撐不到終點的路徑比例", f"{sm['prob_depleted_by_end']:.1%}")
    k2.metric("所需備用金 P50", f"{sm['required_reserve_p50']:,.0f}")
    k3.metric("所需備用金 P75", f"{sm['required_reserve_p75']:,.0f}")
    k4.metric("所需備用金 P90", f"{sm['required_reserve_p90']:,.0f}")
    a, b = st.columns(2)
    a.plotly_chart(plots.mc_depletion_hist(mc["depletion_age"], mp.end_age), use_container_width=True)
    b.plotly_chart(plots.mc_required_reserve_hist(mc["required_reserve"], mp.end_age), use_container_width=True)
    st.plotly_chart(plots.mc_balance_fan(mc["balance"], mp), use_container_width=True)

with tab4:
    sens = sensitivity(base)
    st.plotly_chart(plots.tornado_chart(sens, sens.attrs["reference"]), use_container_width=True)
    st.dataframe(sens.drop(columns="name"), use_container_width=True)
    st.caption("每次只改動一個參數（低/高值），其餘維持目前設定；指標為確定性情境下『撐到終點所需備用金』。")

st.divider()
col = st.columns(2)
with col[0]:
    st.subheader("自訂問答")
    target = st.radio("撐到幾歲", [90, 95], horizontal=True)
    st.write(f"目前設定下，撐到 {target} 歲所需備用金（確定性）：**{required_reserve(base, target):,.0f} 元**")
with col[1]:
    st.caption("模型限制請見 MODEL_LIMITATIONS.md。")
