"""分析層：必要備用金、情境比較、Monte Carlo（假設情境模擬）、敏感度（龍捲風圖）。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .params import Params, Scenario, SCENARIOS
from .model import (Shocks, deterministic_shocks, build_components, net_before_trust,
                    run_reserve, path_events, simulate_deterministic, _cum_factor)


# ------------------------------------------------------------------
# 必要備用金：能讓「整個期間資金缺口為 0」的最小入住日備用金
# ------------------------------------------------------------------
def required_reserve_from_components(p: Params, c: dict[str, np.ndarray], tol: float = 1.0) -> np.ndarray:
    """回傳 (n,) 陣列。

    固定月費（或費率=0）時信託費與餘額無關 → 有封閉解：
        R = max(0, −min_t Σ_{k≤t} net_k)
    費率計價時信託費依餘額而定 → 以向量化二分法求解（餘額越高、可支撐性單調提高）。
    """
    pre = net_before_trust(c)
    n, T = pre.shape
    if p.trust_fee_mode == "fixed" or p.trust_fee_rate_annual == 0:
        fee = p.trust_fee_fixed_monthly if p.trust_fee_mode == "fixed" else 0.0
        cum = np.cumsum(pre - fee, axis=1)
        return np.maximum(0.0, -cum.min(axis=1))

    def ok(R):
        return run_reserve(p, c, R)["shortfall"].sum(axis=1) <= 1e-6

    lo = np.zeros(n)
    hi = np.maximum(1e6, np.abs(pre).sum(axis=1))
    for _ in range(40):                       # 先確保 hi 足夠
        good = ok(hi)
        if good.all():
            break
        hi = np.where(good, hi, hi * 2)
    already = ok(lo)
    for _ in range(60):
        mid = (lo + hi) / 2
        good = ok(mid)
        hi = np.where(good, mid, hi)
        lo = np.where(good, lo, mid)
        if (hi - lo).max() < tol:
            break
    return np.where(already, 0.0, hi)


def required_reserve(p: Params, target_age: int | None = None) -> float:
    """確定性情境下，撐到 target_age（預設 p.end_age）所需最小備用金。"""
    q = p if target_age is None else p.with_overrides(end_age=target_age)
    q.validate()
    c = build_components(q, deterministic_shocks(q))
    return float(required_reserve_from_components(q, c)[0])


# ------------------------------------------------------------------
# 情境比較
# ------------------------------------------------------------------
def compare_scenarios(base: Params, scenarios: dict[str, Scenario] | None = None,
                      ages=(90, 95)):
    """回傳 (摘要 DataFrame, {key: 逐月 DataFrame})。"""
    scenarios = scenarios or SCENARIOS
    rows, dfs = [], {}
    for key, sc in scenarios.items():
        p = sc.build(base)
        df, s = simulate_deterministic(p)
        dfs[key] = df
        row = dict(情境=sc.name, key=key,
                   首次負現金流年齡=s["first_negative_cashflow_age"],
                   備用金開始動用年齡=s["reserve_first_used_age"],
                   資金耗盡年齡=s["depletion_label"],
                   累積資金缺口=s["cumulative_shortfall"],
                   期末剩餘備用金=s["final_reserve"],
                   首月經常性淨現金流=float(df["net_cashflow"].iloc[0] + df["one_time"].iloc[0]))
        for a in ages:
            if a > p.move_in_age:
                row[f"撐到{a}歲所需備用金"] = required_reserve(p, a)
        rows.append(row)
    return pd.DataFrame(rows), dfs


# ------------------------------------------------------------------
# Monte Carlo（假設情境模擬；不是對真實機率的預測）
# ------------------------------------------------------------------
def _vacancy_occupancy(p: Params, n: int, rng: np.random.Generator) -> np.ndarray:
    """每年空租月數 ~ Binomial(12, 平均空租月數/12)，空租月份在該年內隨機分佈。"""
    T, Y = p.months(), p.years()
    pv = p.vacancy_months_per_year / 12
    vac = rng.binomial(12, pv, size=(n, Y))                     # (n,Y)
    ranks = rng.random((n, Y, 12)).argsort(axis=2).argsort(axis=2)
    vacant = ranks < vac[:, :, None]                            # (n,Y,12)
    occ = (~vacant).reshape(n, Y * 12).astype(float)[:, :T]
    return occ


def _lognormal_events(prob: float, mean_cost: float, cv: float, infl: np.ndarray,
                      T: int, Y: int, n: int, rng: np.random.Generator) -> np.ndarray:
    """每年以機率 prob 發生一次事件，費用 ~ Lognormal(均值=mean_cost, 變異係數=cv)，月份隨機。"""
    out = np.zeros((n, T))
    if prob <= 0 or mean_cost <= 0:
        return out
    happen = rng.random((n, Y)) < min(prob, 1.0)
    sigma2 = np.log(1 + cv ** 2)
    mu = np.log(mean_cost) - sigma2 / 2
    cost = rng.lognormal(mu, np.sqrt(sigma2), size=(n, Y))
    month_in_year = rng.integers(0, 12, size=(n, Y))
    for yv in range(Y):
        m = yv * 12 + month_in_year[:, yv]
        valid = happen[:, yv] & (m < T)
        rows = np.where(valid)[0]
        out[rows, m[rows]] += cost[rows, yv] * infl[rows, yv]
    return out


def monte_carlo_shocks(p: Params, n: int, seed: int | None = 42) -> Shocks:
    rng = np.random.default_rng(seed)
    T, Y = p.months(), p.years()
    rent = _cum_factor(p.rent_growth, p.mc_rent_growth_sd, Y, n, rng)
    fac = _cum_factor(p.facility_growth, p.mc_facility_growth_sd, Y, n, rng)
    care = _cum_factor(p.care_growth, p.mc_care_growth_sd, Y, n, rng)
    infl = _cum_factor(p.inflation, p.mc_inflation_sd, Y, n, rng)
    occ = _vacancy_occupancy(p, n, rng)
    major = _lognormal_events(1 / p.major_repair_interval_years if p.major_repair_interval_years > 0 else 0,
                              p.major_repair_cost, p.mc_repair_cv, infl, T, Y, n, rng)
    med = _lognormal_events(p.medical_shock_annual_prob, p.medical_shock_cost,
                            p.mc_repair_cv, infl, T, Y, n, rng)
    return Shocks(rent, fac, care, infl, occ, major, med)


def monte_carlo(p: Params, n: int = 2000, seed: int | None = 42,
                reserve0: float | None = None) -> dict:
    """回傳路徑層級結果與彙總。所有結果皆為『假設情境模擬』。"""
    p.validate()
    s = monte_carlo_shocks(p, n, seed)
    c = build_components(p, s)
    R0 = p.initial_reserve if reserve0 is None else reserve0
    r = run_reserve(p, c, R0)
    ev = path_events(p, r)
    fd = ev["first_depletion"]
    depl_age = np.where(fd >= 0, p.move_in_age + fd / 12, np.nan)
    need = required_reserve_from_components(p, c)
    cum_short = r["shortfall"].sum(axis=1)
    final = r["balance"][:, -1]
    summary = dict(
        n_paths=n,
        prob_depleted_by_end=float((fd >= 0).mean()),
        prob_depleted_by_90=float(((fd >= 0) & (p.move_in_age + fd / 12 <= 90)).mean()) if p.end_age >= 90 else None,
        final_reserve_p10=float(np.percentile(final, 10)),
        final_reserve_p50=float(np.percentile(final, 50)),
        final_reserve_p90=float(np.percentile(final, 90)),
        required_reserve_p50=float(np.percentile(need, 50)),
        required_reserve_p75=float(np.percentile(need, 75)),
        required_reserve_p90=float(np.percentile(need, 90)),
        mean_cumulative_shortfall=float(cum_short.mean()),
        note="假設情境模擬：分布為明確標示的假設，不代表真實發生機率。",
    )
    return dict(depletion_age=depl_age, required_reserve=need, cumulative_shortfall=cum_short,
                final_reserve=final, balance=r["balance"], summary=summary)


# ------------------------------------------------------------------
# 敏感度：每次只動一個參數（低/高），觀察「必要備用金」變化
# ------------------------------------------------------------------
DEFAULT_SENSITIVITY: list[tuple[str, str, float | int, float | int]] = [
    ("rent_monthly", "每月租金", 0.8, 1.2),            # 倍數
    ("vacancy_months_per_year", "每年空租月數", 0.0, 4.0),   # 絕對值
    ("mgmt_fee_rate", "包租代管費率", 0.05, 0.15),
    ("rent_growth", "年租金成長率", -0.01, 0.03),
    ("repair_monthly", "每月修繕預留金", 0.5, 2.0),       # 倍數
    ("facility_monthly", "養生村月費", 0.8, 1.2),        # 倍數
    ("facility_growth", "養生村費用成長率", 0.01, 0.045),
    ("care_monthly", "額外照護費", 0.5, 2.0),            # 倍數
    ("care_growth", "照護費成長率", 0.015, 0.05),
    ("inflation", "一般通膨率", 0.005, 0.03),
    ("other_income_monthly", "其他退休收入", 0.7, 1.3),   # 倍數
]
_MULT = {"rent_monthly", "repair_monthly", "facility_monthly", "care_monthly", "other_income_monthly"}


def sensitivity(base: Params, items=None) -> pd.DataFrame:
    items = items or DEFAULT_SENSITIVITY
    ref = required_reserve(base)
    rows = []
    for name, label, lo, hi in items:
        def val(x):
            return getattr(base, name) * x if name in _MULT else x
        r_lo = required_reserve(base.with_overrides(**{name: val(lo)}))
        r_hi = required_reserve(base.with_overrides(**{name: val(hi)}))
        rows.append(dict(參數=label, name=name,
                         低值=val(lo), 高值=val(hi),
                         低值所需備用金=r_lo, 高值所需備用金=r_hi,
                         影響幅度=abs(r_hi - r_lo)))
    out = pd.DataFrame(rows).sort_values("影響幅度", ascending=False).reset_index(drop=True)
    out.attrs["reference"] = ref
    return out
