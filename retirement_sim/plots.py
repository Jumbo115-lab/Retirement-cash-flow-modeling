"""Plotly 圖表。需要 plotly（見 requirements.txt）。"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .params import Params

NOT_DEPLETED = "模擬期間內未耗盡"


def cashflow_chart(df: pd.DataFrame, title="每月現金流") -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=df["age"], y=df["net_cashflow"], name="當月淨現金流",
                marker_color=np.where(df["net_cashflow"] >= 0, "#2a9d8f", "#e76f51"))
    fig.add_hline(y=0, line_width=1, line_color="gray")
    fig.update_layout(title=title, xaxis_title="年齡", yaxis_title="元／月", bargap=0)
    return fig


def reserve_chart(dfs: dict[str, pd.DataFrame], names: dict[str, str]) -> go.Figure:
    fig = go.Figure()
    for k, df in dfs.items():
        fig.add_scatter(x=df["age"], y=df["reserve_balance"], mode="lines", name=names.get(k, k))
    fig.update_layout(title="退休備用金餘額（餘額不會為負；不足部分記為資金缺口）",
                      xaxis_title="年齡", yaxis_title="元")
    return fig


def depletion_age_chart(table: pd.DataFrame, move_in_age: int, end_age: int) -> go.Figure:
    """table 需有「情境」與「資金耗盡年齡」（字串：'87.0 歲' 或 NOT_DEPLETED）。"""
    ages, labels = [], []
    for v in table["資金耗盡年齡"]:
        if v == NOT_DEPLETED:
            ages.append(end_age - move_in_age); labels.append(NOT_DEPLETED)   # 條長 = 整段期間，並註明未耗盡
        else:
            a = float(str(v).replace(" 歲", ""))
            ages.append(a - move_in_age); labels.append(f"{a:.1f} 歲")
    fig = go.Figure(go.Bar(x=table["情境"], y=[a + move_in_age for a in ages], text=labels,
                           textposition="outside",
                           marker_color=["#2a9d8f" if l == NOT_DEPLETED else "#e76f51" for l in labels]))
    fig.add_hline(y=end_age, line_dash="dash", annotation_text=f"模擬終點 {end_age} 歲")
    fig.update_layout(title="各情境資金耗盡年齡（綠色＝模擬期間內未耗盡）",
                      yaxis_title="年齡", yaxis_range=[move_in_age, end_age + 3])
    return fig


def shortfall_vs_remaining_chart(table: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=table["情境"], y=table["累積資金缺口"], name="累積資金缺口", marker_color="#e76f51")
    fig.add_bar(x=table["情境"], y=table["期末剩餘備用金"], name="期末剩餘備用金", marker_color="#2a9d8f")
    fig.update_layout(title="各情境累積資金缺口 vs 期末剩餘備用金", barmode="group", yaxis_title="元")
    return fig


def mc_depletion_hist(depl_age: np.ndarray, end_age: int) -> go.Figure:
    depleted = depl_age[~np.isnan(depl_age)]
    n_not = int(np.isnan(depl_age).sum())
    fig = go.Figure()
    if len(depleted):
        fig.add_histogram(x=depleted, nbinsx=30, name="資金耗盡年齡", marker_color="#e76f51")
    fig.update_layout(
        title=f"Monte Carlo（假設情境模擬）資金耗盡年齡分布；另有 {n_not} / {len(depl_age)} 條路徑模擬期間內未耗盡",
        xaxis_title="年齡", yaxis_title="路徑數")
    fig.add_vline(x=end_age, line_dash="dash")
    return fig


def mc_required_reserve_hist(need: np.ndarray, end_age: int) -> go.Figure:
    fig = go.Figure(go.Histogram(x=need, nbinsx=40, marker_color="#457b9d"))
    for q, dash in ((50, "dot"), (90, "dash")):
        fig.add_vline(x=float(np.percentile(need, q)), line_dash=dash,
                      annotation_text=f"P{q}")
    fig.update_layout(title=f"Monte Carlo（假設情境模擬）撐到 {end_age} 歲所需備用金分布",
                      xaxis_title="元", yaxis_title="路徑數")
    return fig


def mc_balance_fan(balance: np.ndarray, p: Params) -> go.Figure:
    age = p.move_in_age + np.arange(balance.shape[1]) / 12
    fig = go.Figure()
    p10, p50, p90 = (np.percentile(balance, q, axis=0) for q in (10, 50, 90))
    fig.add_scatter(x=age, y=p90, mode="lines", line=dict(width=0), showlegend=False)
    fig.add_scatter(x=age, y=p10, mode="lines", line=dict(width=0), fill="tonexty",
                    fillcolor="rgba(69,123,157,0.2)", name="P10–P90")
    fig.add_scatter(x=age, y=p50, mode="lines", name="中位數", line=dict(color="#1d3557"))
    fig.update_layout(title="Monte Carlo（假設情境模擬）備用金餘額區間", xaxis_title="年齡", yaxis_title="元")
    return fig


def tornado_chart(sens: pd.DataFrame, reference: float) -> go.Figure:
    s = sens.iloc[::-1]
    fig = go.Figure()
    fig.add_bar(y=s["參數"], x=s["低值所需備用金"] - reference, base=reference, orientation="h",
                name="低值", marker_color="#2a9d8f")
    fig.add_bar(y=s["參數"], x=s["高值所需備用金"] - reference, base=reference, orientation="h",
                name="高值", marker_color="#e76f51")
    fig.add_vline(x=reference, line_color="gray")
    fig.update_layout(title="敏感度：各參數變動對『撐到終點所需備用金』的影響（每次只動一個參數）",
                      barmode="overlay", xaxis_title="所需備用金（元）")
    return fig
