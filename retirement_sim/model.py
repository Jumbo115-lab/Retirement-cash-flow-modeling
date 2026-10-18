"""逐月現金流引擎（向量化：同時模擬 n 條路徑；n=1 即確定性情境）。

流程
1. build_components(): 依參數與「衝擊」(Shocks) 產生每月各項收支（不含信託費）。
2. run_reserve(): 逐月滾動備用金；信託費依計價方式處理；不足時記錄資金缺口，餘額不得為負。
3. simulate_deterministic(): 取期望值衝擊，輸出逐月 DataFrame 與摘要。

公式（每月 m，年度索引 y = m // 12，金額為入住日名目幣值，逐年年初調整）
    實收租金   = 租金 × (1+租金成長)^y × 出租率           （租金保證情境：× 保證比例，忽略空租）
    可用現金流 = 實收租金 − 包租代管費 − 修繕與房屋支出 − 信託費
                 − 養生村費用 − 照護與生活與醫療 + 其他退休收入 − 一次性支出(僅 m=0)
    備用金_m   = max(0, 備用金_{m-1} + 可用現金流_m)
    資金缺口_m = max(0, −(備用金_{m-1} + 可用現金流_m))
    房屋市值不進入任何公式。
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd

from .params import Params


@dataclass
class Shocks:
    """所有隨機/確定性衝擊，形狀皆為 (n, T) 或 (n, Y)。"""
    rent_factor: np.ndarray        # (n, Y) 租金累積成長因子
    facility_factor: np.ndarray    # (n, Y)
    care_factor: np.ndarray        # (n, Y)
    infl_factor: np.ndarray        # (n, Y)
    occupancy: np.ndarray          # (n, T) 出租率 0–1（確定性為平滑期望值）
    major_repair: np.ndarray       # (n, T) 大修費用（已含通膨，入住日幣值×通膨因子）
    medical_event: np.ndarray      # (n, T) 重大醫療事件費用（已含通膨）

    @property
    def n(self) -> int:
        return self.rent_factor.shape[0]


def _cum_factor(mean: float, sd: float, years: int, n: int,
                rng: np.random.Generator | None) -> np.ndarray:
    """逐年成長因子；第 0 年因子=1（入住日價格），第 y 年 = Π(1+g_k), k=1..y。"""
    if rng is None or sd == 0:
        g = np.full((n, years), mean)
    else:
        g = rng.normal(mean, sd, size=(n, years))
    g = np.clip(g, -0.5, 1.0)   # 避免極端值造成負價格
    fac = np.ones((n, years))
    if years > 1:
        fac[:, 1:] = np.cumprod(1 + g[:, 1:], axis=1)
    return fac


def deterministic_shocks(p: Params) -> Shocks:
    T, Y = p.months(), p.years()
    rent = _cum_factor(p.rent_growth, 0, Y, 1, None)
    fac = _cum_factor(p.facility_growth, 0, Y, 1, None)
    care = _cum_factor(p.care_growth, 0, Y, 1, None)
    infl = _cum_factor(p.inflation, 0, Y, 1, None)
    y_idx = np.arange(T) // 12

    occ = np.full((1, T), 1 - p.vacancy_months_per_year / 12)

    major = np.zeros((1, T))
    if p.major_repair_interval_years > 0:
        k = 1
        while True:
            m = int(round(12 * p.major_repair_interval_years * k)) - 1  # 該間隔年的最後一個月
            if m >= T:
                break
            major[0, m] += p.major_repair_cost * infl[0, y_idx[m]]
            k += 1

    # 重大醫療事件：確定性情境以「期望值」攤入每月（機率×費用÷12）
    med = np.zeros((1, T))
    med[0, :] = (p.medical_shock_annual_prob * p.medical_shock_cost / 12) * infl[0, y_idx]
    return Shocks(rent, fac, care, infl, occ, major, med)


def build_components(p: Params, s: Shocks) -> dict[str, np.ndarray]:
    """回傳每月各項收支（正數表金額；不含信託費）。形狀 (n, T)。"""
    T = p.months()
    y = np.arange(T) // 12
    age = p.move_in_age + np.arange(T) / 12

    rent_gross = p.rent_monthly * s.rent_factor[:, y]
    if p.guarantee_enabled:
        rent_collected = rent_gross * p.guarantee_payout_ratio
    else:
        rent_collected = rent_gross * s.occupancy
    mgmt_fee = p.mgmt_fee_rate * rent_collected

    infl = s.infl_factor[:, y]
    repairs = p.repair_monthly * infl + s.major_repair
    tax_ins = p.tax_insurance_monthly * infl

    facility = p.facility_monthly * s.facility_factor[:, y]
    care_on = (age >= p.care_start_age).astype(float)[None, :]
    care = p.care_monthly * s.care_factor[:, y] * care_on
    living = p.living_monthly * infl
    medical = p.medical_monthly_extra * infl + s.medical_event

    other_income = p.other_income_monthly * (1 + p.other_income_growth) ** y
    other_income = np.broadcast_to(other_income, rent_gross.shape).copy()

    one_time = np.zeros_like(rent_gross)
    one_time[:, 0] = p.deposit + p.other_one_time + p.trust_signup_fee

    return dict(rent_gross=rent_gross, rent_collected=rent_collected, mgmt_fee=mgmt_fee,
                repairs=repairs, tax_ins=tax_ins, facility=facility, care=care,
                living=living, medical=medical, other_income=other_income,
                one_time=one_time)


def net_before_trust(c: dict[str, np.ndarray]) -> np.ndarray:
    return (c["rent_collected"] - c["mgmt_fee"] - c["repairs"] - c["tax_ins"]
            - c["facility"] - c["care"] - c["living"] - c["medical"]
            + c["other_income"] - c["one_time"])


def run_reserve(p: Params, c: dict[str, np.ndarray], reserve0, keep_detail: bool = False):
    """逐月滾動備用金。reserve0 為標量或 (n,) 陣列。

    回傳 dict：balance (n,T) 月底餘額、shortfall (n,T) 當月未能支付金額、
    trust_fee、net (含信託費的當月現金流)、drawn (n,T) 當月由備用金補足的金額。
    """
    pre = net_before_trust(c)
    n, T = pre.shape
    b = np.broadcast_to(np.asarray(reserve0, dtype=float), (n,)).copy()
    balance = np.empty((n, T)); shortfall = np.zeros((n, T))
    fee_arr = np.empty((n, T)); net_arr = np.empty((n, T)); drawn = np.zeros((n, T))
    rate_m = p.trust_fee_rate_annual / 12
    for m in range(T):
        if p.trust_fee_mode == "rate":
            fee = rate_m * b           # 月初餘額計費
        else:
            fee = np.full(n, p.trust_fee_fixed_monthly)
        net = pre[:, m] - fee
        x = b + net
        sf = np.where(x < 0, -x, 0.0)
        # 當月由備用金補足 = 當月負現金流中，備用金實際能支付的部分
        drawn[:, m] = np.where(net < 0, np.minimum(b, -net), 0.0)
        b = np.maximum(x, 0.0)
        balance[:, m] = b; shortfall[:, m] = sf
        fee_arr[:, m] = fee; net_arr[:, m] = net
    return dict(balance=balance, shortfall=shortfall, trust_fee=fee_arr,
                net=net_arr, drawn=drawn)


def _first_true_index(mask: np.ndarray) -> np.ndarray:
    """每列第一個 True 的位置；沒有則為 -1。"""
    has = mask.any(axis=1)
    idx = mask.argmax(axis=1)
    return np.where(has, idx, -1)


def path_events(p: Params, r: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """每條路徑的關鍵事件月份（-1 = 模擬期間內未發生）。"""
    first_neg = _first_true_index(r["net"] < 0)
    first_drawn = _first_true_index(r["drawn"] > 0)
    first_depl = _first_true_index(r["shortfall"] > 0)
    return dict(first_negative=first_neg, first_drawn=first_drawn, first_depletion=first_depl)


def month_to_age(p: Params, m: int):
    return None if m < 0 else p.move_in_age + m / 12


def simulate_deterministic(p: Params, reserve0: float | None = None):
    """單一確定性情境。回傳 (逐月 DataFrame, 摘要 dict)。"""
    p.validate()
    s = deterministic_shocks(p)
    c = build_components(p, s)
    r0 = p.initial_reserve if reserve0 is None else reserve0
    r = run_reserve(p, c, r0)
    T = p.months()
    t = np.arange(T)
    pre = net_before_trust(c)
    df = pd.DataFrame({
        "month": t,
        "age": p.move_in_age + t / 12,
        "rent_gross": c["rent_gross"][0],
        "rent_collected": c["rent_collected"][0],
        "mgmt_fee": c["mgmt_fee"][0],
        "repairs": c["repairs"][0],
        "tax_insurance": c["tax_ins"][0],
        "trust_fee": r["trust_fee"][0],
        "facility": c["facility"][0],
        "care": c["care"][0],
        "living": c["living"][0],
        "medical": c["medical"][0],
        "other_income": c["other_income"][0],
        "one_time": c["one_time"][0],
        "net_cashflow": r["net"][0],
        "drawn_from_reserve": r["drawn"][0],
        "reserve_balance": r["balance"][0],
        "shortfall": r["shortfall"][0],
    })
    df["cumulative_shortfall"] = df["shortfall"].cumsum()
    df["cashflow_negative"] = df["net_cashflow"] < 0
    df["reserve_in_use"] = df["drawn_from_reserve"] > 0
    df["depleted"] = df["shortfall"] > 0
    ev = path_events(p, r)
    summary = summarize(p, df, ev, int(0))
    return df, summary


def summarize(p: Params, df: pd.DataFrame, ev: dict, i: int = 0) -> dict:
    fn, fd, fx = int(ev["first_negative"][i]), int(ev["first_drawn"][i]), int(ev["first_depletion"][i])
    depl_age = month_to_age(p, fx)
    return dict(
        first_negative_cashflow_age=month_to_age(p, fn),
        reserve_first_used_age=month_to_age(p, fd),
        depletion_age=depl_age,   # None = 模擬期間內未耗盡
        depletion_label=("模擬期間內未耗盡" if depl_age is None else f"{depl_age:.1f} 歲"),
        negative_cashflow_months=int(df["cashflow_negative"].sum()),
        cumulative_shortfall=float(df["shortfall"].sum()),
        final_reserve=float(df["reserve_balance"].iloc[-1]),
        min_reserve=float(df["reserve_balance"].min()),
        total_net_cashflow=float(df["net_cashflow"].sum()),
        initial_net_cashflow=float(df["net_cashflow"].iloc[0]),
    )
