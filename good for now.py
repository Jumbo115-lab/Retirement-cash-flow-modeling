import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

# ============================================================
# 頁面設定
# ============================================================
st.set_page_config(
    page_title="永豐全齡安心生態圈｜商業可行性分析",
    layout="wide"
)

st.title("永豐全齡安心生態圈")
st.caption(
    "智慧信託、房產租金與退休現金流整合分析｜"
    "客戶端退休可行性與銀行端商業可行性"
)

# ============================================================
# 共用工具：金額格式
# ============================================================
def money(value):
    return f"${value:,.0f}"


def money_wan(value):
    return f"{value / 10000:,.1f} 萬元"


# ============================================================
# Model A 工具：退休現金流模擬
# ============================================================
def simulate_retirement(
    rent_monthly,
    rent_growth,
    sc_monthly_fee,
    sc_growth,
    inflation,
    current_reserve,
    include_pension,
    pension_monthly,
    pension_start_age,
    management_fee_rate,
    living_cost_monthly,
    vacancy_months,
    rent_drop_rate,
    guarantee_enabled=False,
    guarantee_monthly=32000,
    guarantee_term_years=5,
    months=300
):
    """
    模擬 70 歲至 95 歲的退休現金流。

    保證租金：
    - 只在啟用契約情境且尚未超過契約期限時生效。
    - 契約期限內使用設定的每月保證租金。
    - 未假設契約租金自動隨通膨調升。
    - 契約到期後回到一般出租情境。

    注意：
    - 管理費率、空租月份、租金下降比例等均為模型假設。
    - shortfall 是當月現金流超過可用備用金後的未覆蓋缺口。
    """

    age_axis = 70 + np.arange(months) / 12

    net_cash_flow = np.zeros(months)
    reserve_fund = np.zeros(months)
    shortfall = np.zeros(months)

    rent_income_series = np.zeros(months)
    pension_series = np.zeros(months)
    sc_expense_series = np.zeros(months)
    living_expense_series = np.zeros(months)
    management_fee_series = np.zeros(months)

    reserve = float(current_reserve)

    for m in range(months):
        year = m // 12
        age_now = 70 + m / 12

        contract_active = (
            guarantee_enabled
            and year < guarantee_term_years
        )

        if contract_active:
            # 契約期限內：採用使用者輸入的保證租金
            gross_rent = guarantee_monthly
        else:
            # 一般出租：考慮租金成長、租金下降及空租
            effective_rent = (
                rent_monthly
                * ((1 + rent_growth) ** year)
                * (1 - rent_drop_rate)
            )

            effective_occupied_months = 12 - vacancy_months

            gross_rent = (
                effective_rent
                * effective_occupied_months
                / 12
            )

        management_fee = gross_rent * management_fee_rate

        sc_expense = (
            sc_monthly_fee
            * ((1 + sc_growth) ** year)
        )

        living_expense = (
            living_cost_monthly
            * ((1 + inflation) ** year)
        )

        if include_pension and age_now >= pension_start_age:
            pension_income = pension_monthly
        else:
            pension_income = 0

        monthly_flow = (
            gross_rent
            - management_fee
            - sc_expense
            - living_expense
            + pension_income
        )

        net_cash_flow[m] = monthly_flow
        rent_income_series[m] = gross_rent
        management_fee_series[m] = management_fee
        sc_expense_series[m] = sc_expense
        living_expense_series[m] = living_expense
        pension_series[m] = pension_income

        balance_before_floor = reserve + monthly_flow

        # 備用金最低為零；不足的部分記錄為資金缺口
        reserve_fund[m] = max(0, balance_before_floor)

        if balance_before_floor < 0:
            shortfall[m] = -balance_before_floor

        reserve = reserve_fund[m]

    cumulative_flow = np.cumsum(net_cash_flow)

    # 避免整個模擬期間出現未覆蓋缺口所需的最低初始備用金
    required_initial_reserve = max(
        0,
        -float(cumulative_flow.min())
    )

    # 首次出現無法由當時備用金覆蓋的缺口
    gap_indices = np.where(shortfall > 0)[0]

    if len(gap_indices) > 0:
        first_gap_age = float(age_axis[gap_indices[0]])
        first_gap_month = int(gap_indices[0] + 1)
    else:
        first_gap_age = None
        first_gap_month = None

    return {
        "age_axis": age_axis,
        "net_cash_flow": net_cash_flow,
        "reserve_fund": reserve_fund,
        "shortfall": shortfall,
        "rent_income": rent_income_series,
        "pension_income": pension_series,
        "sc_expense": sc_expense_series,
        "living_expense": living_expense_series,
        "management_fee": management_fee_series,
        "required_initial_reserve": required_initial_reserve,
        "total_shortfall": float(shortfall.sum()),
        "first_gap_age": first_gap_age,
        "first_gap_month": first_gap_month,
        "ending_reserve": float(reserve_fund[-1]),
        "months": months
    }


# ============================================================
# Model B 工具：銀行端財務模型（AUM 由下而上計算）
# ============================================================
MOVE_IN_AGE = 70      # 與 Model A 一致：70 歲入住養生村
MODEL_END_AGE = 95    # 與 Model A 一致：模擬至 95 歲


def money_auto(value):
    """大數字自動換單位：>= 1 億用「億元」，否則用「萬元」。"""
    sign = "-" if value < 0 else ""
    v = abs(value)
    if v >= 100_000_000:
        return f"{sign}{v / 100_000_000:,.2f} 億元"
    return f"{sign}{v / 10_000:,.1f} 萬元"


def dca_balance(monthly, annual_return, years):
    """
    每月定期定額投入、月複利下的累積餘額（月底投入）。
    years 可以是數字或陣列；小於 0 時視為 0。
    """
    n = np.maximum(np.asarray(years, dtype=float), 0.0) * 12
    r = (1 + annual_return) ** (1 / 12) - 1

    if abs(r) < 1e-12:
        return monthly * n

    return monthly * ((1 + r) ** n - 1) / r


def build_reserve_curves(
    sign_ages,
    dca_monthly,
    dca_return,
    reserve_initial,
    a_kwargs
):
    """
    為每個簽約年齡取得「70 歲入住後」的信託備用金曲線。

    作法：
    - 入住時信託專戶資產 = max(設定的初始備用金, 累積期定期定額累積到 70 歲的金額)。
      累積資產於入住時轉入信託專戶，不重複計算。
    - 直接呼叫 Model A 的 simulate_retirement()，
      因此 Model A 的租金、養生村費用、勞保年金等設定會連動到銀行端 AUM。
    """
    curve_of_age = {}
    cache = {}

    for a0 in sign_ages:
        dca_at_move_in = float(
            dca_balance(dca_monthly, dca_return, MOVE_IN_AGE - a0)
        )
        pool_initial = max(reserve_initial, dca_at_move_in)

        # 以萬元為單位歸併，避免重複呼叫 Model A
        key = int(round(pool_initial / 10_000.0)) * 10_000

        if key not in cache:
            result = simulate_retirement(
                current_reserve=key,
                **a_kwargs
            )

            x = np.concatenate((
                [float(MOVE_IN_AGE)],
                result["age_axis"] + 1 / 12
            ))
            pool = np.concatenate((
                [float(key)],
                result["reserve_fund"]
            ))
            rent = np.concatenate((
                [result["rent_income"][0]],
                result["rent_income"]
            ))

            cache[key] = {
                "key": key,
                "x": x,
                "pool": pool,
                "rent": rent
            }

        curve_of_age[a0] = cache[key]

    return curve_of_age


def per_customer_aum(
    age,
    tenure_years,
    curve,
    dca_monthly,
    dca_return,
    include_float,
    float_days
):
    """
    單一客戶在某年齡的 AUM，拆成三塊：
    1. 豐存股累積資產：簽約後到 70 歲前，每月定期定額累積。
    2. 信託備用金池：70 歲後，引用 Model A 的備用金曲線。
    3. 租金過水資金：70 歲後，租金流入信託專戶到支付養生村費用之間的平均停留資金（選用）。
    """
    age = np.asarray(age, dtype=float)
    tenure = np.asarray(tenure_years, dtype=float)

    accumulating = age < MOVE_IN_AGE
    retired = (age >= MOVE_IN_AGE) & (age <= MODEL_END_AGE)

    dca = np.where(
        accumulating,
        dca_balance(dca_monthly, dca_return, tenure),
        0.0
    )

    pool = np.where(
        retired,
        np.interp(age, curve["x"], curve["pool"]),
        0.0
    )

    if include_float:
        float_fund = np.where(
            retired,
            np.interp(age, curve["x"], curve["rent"]) * float_days / 30.0,
            0.0
        )
    else:
        float_fund = np.zeros_like(age)

    return dca, pool, float_fund


def lifecycle_curve(
    sign_age,
    dca_monthly,
    dca_return,
    reserve_initial,
    include_float,
    float_days,
    a_kwargs
):
    """單一客戶從簽約到 95 歲的 AUM 軌跡（用於示意圖）。"""
    curves = build_reserve_curves(
        [sign_age],
        dca_monthly,
        dca_return,
        reserve_initial,
        a_kwargs
    )
    curve = curves[sign_age]

    ages = np.arange(sign_age, MODEL_END_AGE + 1e-9, 1 / 12)

    dca, pool, float_fund = per_customer_aum(
        ages,
        ages - sign_age,
        curve,
        dca_monthly,
        dca_return,
        include_float,
        float_days
    )

    return ages, dca, pool, float_fund


def build_bank_model(
    start_new,
    annual_add,
    drop_rate,
    years,
    initial_investment,
    trust_setup_fee,
    trust_mgmt_fee_rate,
    agent_referral_fee,
    fixed_cost_annual,
    annual_cost_saving,
    acquisition_cost,
    sign_age_min,
    sign_age_max,
    dca_monthly,
    dca_return,
    dca_fee_rate,
    dca_aum_fee_rate,
    reserve_initial,
    include_float,
    float_days,
    float_spread,
    a_kwargs
):
    """
    以客戶簽約年度分群（cohort）建立銀行端模型。

    客戶結構：
    - 每年新增客戶在簽約年齡區間內平均分佈（每個年齡一組）。
    - 假設每年年中簽約；新客戶簽約當年不流失，之後每年依流失率減少。
    - 年底有效客戶數 = 年初既有客戶 + 新增客戶 − 流失客戶，
      與簡化版加總結果一致。

    AUM：
    - 累積期（簽約後至 70 歲前）：豐存股定期定額累積資產。
    - 入住後（70–95 歲）：信託備用金池（引用 Model A）＋租金過水資金（選用）。
    - 年底 AUM 以年底客戶數計算；平均 AUM 以年初與年底平均計算，
      收入依平均 AUM 與平均客戶數估算。

    收入：
    - 信託簽約費：新客戶 × 簽約費。
    - 信託管理費：平均備用金池 × 管理費率。
    - 豐存股手續費：累積期客戶的年度投入金額 × 手續費率。
    - 累積期資產通路收益：平均累積期資產 × 通路收益率（預設為 0，需有商品條件才設定）。
    - 包租代管轉介收入：已入住客戶 × 年轉介收入。
    - 租金過水利差收入：平均過水資金 × 存款利差（選用）。

    成本：每年固定成本 + 新客戶獲客成本；
    「假設節省成本」為正向假設，預設為零。
    """

    sign_ages = list(range(int(sign_age_min), int(sign_age_max) + 1))
    share = 1.0 / len(sign_ages)

    curve_of_age = build_reserve_curves(
        sign_ages,
        dca_monthly,
        dca_return,
        reserve_initial,
        a_kwargs
    )

    # 入住後備用金曲線相同的年齡歸為一組，減少重複計算
    groups = {}
    for a0 in sign_ages:
        groups.setdefault(curve_of_age[a0]["key"], []).append(a0)

    new_by_year = [
        start_new if y == 1 else annual_add
        for y in range(1, years + 1)
    ]

    rows = []
    previous_end = 0.0
    cumulative_operating_profit = 0.0

    for year in range(1, years + 1):
        cohorts = np.arange(1, year + 1)
        new_in_cohort = np.array(new_by_year[:year], dtype=float)
        gap = year - cohorts

        survivors_end = new_in_cohort * (1 - drop_rate) ** gap
        survivors_start = np.where(
            gap == 0,
            0.0,
            new_in_cohort * (1 - drop_rate) ** np.maximum(gap - 1, 0)
        )

        # 年中簽約：年底時已簽約 gap + 0.5 年；年初為 gap − 0.5 年（簽約當年為 0）
        tenure_end = gap + 0.5
        tenure_start = np.maximum(tenure_end - 1.0, 0.0)

        end_dca = end_pool = end_float = 0.0
        avg_dca = avg_pool = avg_float = 0.0
        end_accumulating = end_retired = 0.0
        accumulating_customer_months = 0.0
        retired_average_customers = 0.0

        for key, ages_in_group in groups.items():
            curve = next(
                c for c in curve_of_age.values()
                if c["key"] == key
            )

            a = np.array(ages_in_group, dtype=float)[None, :]
            age_end = a + tenure_end[:, None]
            age_start = a + tenure_start[:, None]

            tenure_end_grid = np.broadcast_to(
                tenure_end[:, None], age_end.shape
            )
            tenure_start_grid = np.broadcast_to(
                tenure_start[:, None], age_start.shape
            )

            dca_e, pool_e, float_e = per_customer_aum(
                age_end, tenure_end_grid, curve,
                dca_monthly, dca_return, include_float, float_days
            )
            dca_s, pool_s, float_s = per_customer_aum(
                age_start, tenure_start_grid, curve,
                dca_monthly, dca_return, include_float, float_days
            )

            s_end = survivors_end[:, None] * share
            s_start = survivors_start[:, None] * share
            s_avg = (s_start + s_end) / 2

            end_dca += (s_end * dca_e).sum()
            end_pool += (s_end * pool_e).sum()
            end_float += (s_end * float_e).sum()

            avg_dca += ((s_start * dca_s + s_end * dca_e) / 2).sum()
            avg_pool += ((s_start * pool_s + s_end * pool_e) / 2).sum()
            avg_float += ((s_start * float_s + s_end * float_e) / 2).sum()

            end_accumulating += (s_end * (age_end < MOVE_IN_AGE)).sum()
            end_retired += (s_end * (age_end >= MOVE_IN_AGE)).sum()

            # 當年度處於累積期的比例（客戶可能在年內跨過 70 歲）
            accumulating_fraction = np.clip(
                (MOVE_IN_AGE - age_start) / (age_end - age_start),
                0.0,
                1.0
            )

            accumulating_customer_months += (
                s_avg * 12 * accumulating_fraction
            ).sum()
            retired_average_customers += (
                s_avg * (1 - accumulating_fraction)
            ).sum()

        new_customers = new_by_year[year - 1]
        lost_customers = previous_end * drop_rate
        ending_customers = float(survivors_end.sum())
        average_customers = (previous_end + ending_customers) / 2

        ending_aum = end_dca + end_pool + end_float
        average_aum = avg_dca + avg_pool + avg_float

        setup_revenue = new_customers * trust_setup_fee
        management_revenue = avg_pool * trust_mgmt_fee_rate
        dca_fee_revenue = (
            dca_fee_rate * dca_monthly * accumulating_customer_months
        )
        dca_aum_revenue = avg_dca * dca_aum_fee_rate
        referral_revenue = agent_referral_fee * retired_average_customers
        float_revenue = avg_float * float_spread

        total_revenue = (
            setup_revenue
            + management_revenue
            + dca_fee_revenue
            + dca_aum_revenue
            + referral_revenue
            + float_revenue
        )

        acquisition_total = new_customers * acquisition_cost

        net_profit = (
            total_revenue
            - fixed_cost_annual
            - acquisition_total
            + annual_cost_saving
        )

        cumulative_operating_profit += net_profit
        cumulative_cash_flow = (
            cumulative_operating_profit - initial_investment
        )

        rows.append({
            "年度": year,
            "新進客戶數": new_customers,
            "流失客戶數": lost_customers,
            "年底有效客戶數": ending_customers,
            "平均有效客戶數": average_customers,
            "年底累積期客戶": end_accumulating,
            "年底已入住客戶": end_retired,
            "年底 AUM": ending_aum,
            "豐存股累積資產": end_dca,
            "信託備用金池": end_pool,
            "租金過水資金": end_float,
            "平均 AUM": average_aum,
            "信託簽約費": setup_revenue,
            "信託管理費": management_revenue,
            "豐存股手續費": dca_fee_revenue,
            "累積期資產通路收益": dca_aum_revenue,
            "包租代管轉介收入": referral_revenue,
            "租金過水利差收入": float_revenue,
            "總收入": total_revenue,
            "年度固定成本": fixed_cost_annual,
            "獲客成本": acquisition_total,
            "假設節省成本": annual_cost_saving,
            "年度淨損益": net_profit,
            "累積現金流": cumulative_cash_flow,
            "收入／平均 AUM（bps）": (
                total_revenue / average_aum * 10000
                if average_aum > 0 else 0.0
            ),
            "每戶平均年收入": (
                total_revenue / average_customers
                if average_customers > 0 else 0.0
            )
        })

        previous_end = ending_customers

    df = pd.DataFrame(rows)

    break_even_rows = df[df["累積現金流"] >= 0]

    if len(break_even_rows) > 0:
        break_even_year = int(
            break_even_rows.iloc[0]["年度"]
        )
        break_even_text = f"第 {break_even_year} 年"
    else:
        break_even_year = None
        break_even_text = f"超過 {years} 年"

    return df, break_even_year, break_even_text


def bank_summary_row(df, break_even_text):
    """把一組財務結果整理成一列比較表。"""
    last = df.iloc[-1]
    n = len(df)
    positive = df[df["年度淨損益"] > 0]

    if len(positive) > 0:
        operating_text = f"第 {int(positive.iloc[0]['年度'])} 年"
    else:
        operating_text = f"超過 {len(df)} 年"

    return {
        f"第 {n} 年有效客戶": int(round(last["年底有效客戶數"])),
        f"第 {n} 年底 AUM（億元）": last["年底 AUM"] / 100_000_000,
        f"{n} 年累積收入（萬元）": df["總收入"].sum() / 10_000,
        f"第 {n} 年累積現金流（萬元）": last["累積現金流"] / 10_000,
        "營運損益轉正": operating_text,
        "預估回本時間": break_even_text
    }


# ============================================================
# 側邊欄：Model A 參數
# ============================================================
st.sidebar.header("模型參數設定")

st.sidebar.subheader("客戶端：退休現金流")

rent_monthly = st.sidebar.number_input(
    "每月租金行情（元）",
    min_value=0,
    value=32000,
    step=1000
)

rent_growth = st.sidebar.slider(
    "租金年成長率（%）",
    min_value=0.0,
    max_value=5.0,
    value=1.7,
    step=0.1
) / 100

sc_monthly_fee = st.sidebar.number_input(
    "養生村基本月費（元）",
    min_value=0,
    value=25000,
    step=1000
)

sc_growth = st.sidebar.slider(
    "養生村月費年成長率（%）",
    min_value=0.0,
    max_value=6.0,
    value=3.0,
    step=0.1
) / 100

inflation = st.sidebar.slider(
    "一般生活費年成長率（%）",
    min_value=0.0,
    max_value=6.0,
    value=2.7,
    step=0.1
) / 100

living_cost_monthly = st.sidebar.number_input(
    "每月基本生活費（元）",
    min_value=0,
    value=15000,
    step=1000
)

current_reserve = st.sidebar.number_input(
    "入住時初始備用金（萬元）",
    min_value=0,
    value=300,
    step=50
) * 10000

management_fee_rate = st.sidebar.slider(
    "包租代管管理費率（%）",
    min_value=0.0,
    max_value=20.0,
    value=10.0,
    step=0.5
) / 100

vacancy_months = st.sidebar.slider(
    "一般出租每年空租月份",
    min_value=0,
    max_value=6,
    value=1,
    step=1
)

rent_drop_rate = st.sidebar.slider(
    "一般出租租金下降幅度（%）",
    min_value=0,
    max_value=50,
    value=0,
    step=5
) / 100

st.sidebar.subheader("勞保年金")

include_pension = st.sidebar.checkbox(
    "納入勞保年金收入",
    value=True
)

pension_monthly = st.sidebar.number_input(
    "每月勞保年金（元）",
    min_value=0,
    value=19200,
    step=1000,
    disabled=not include_pension
)

pension_start_age = st.sidebar.number_input(
    "勞保年金開始領取年齡",
    min_value=60,
    max_value=95,
    value=70,
    step=1
)

st.sidebar.subheader("保證租金契約情境")

guarantee_enabled = st.sidebar.checkbox(
    "啟用保證租金契約情境",
    value=False
)

guarantee_monthly = st.sidebar.number_input(
    "契約每月保證租金（元）",
    min_value=0,
    value=32000,
    step=1000,
    disabled=not guarantee_enabled
)

guarantee_term_years = st.sidebar.slider(
    "保證租金契約期限（年）",
    min_value=1,
    max_value=20,
    value=5,
    step=1,
    disabled=not guarantee_enabled
)

st.sidebar.caption(
    "保證租金預設關閉，代表尚未假設已有正式契約。"
    "金額、期限及適用條件應依合作契約確認。"
)

# ============================================================
# 側邊欄：Model B 參數
# ============================================================
st.sidebar.subheader("銀行端：商業損益")

projection_years = st.sidebar.slider(
    "專案預測年數（年）",
    min_value=5,
    max_value=25,
    value=10,
    step=1
)

initial_investment = st.sidebar.number_input(
    "初始專案投入（萬元）",
    min_value=0,
    value=1850,
    step=50
) * 10000

trust_setup_fee = st.sidebar.number_input(
    "每戶信託簽約費（元）",
    min_value=0,
    value=5000,
    step=500
)

trust_mgmt_fee_rate = st.sidebar.slider(
    "信託年管理費率（%，計於備用金池）",
    min_value=0.1,
    max_value=2.0,
    value=0.3,
    step=0.1
) / 100

agent_referral_fee = st.sidebar.number_input(
    "每戶包租代管轉介年收入（元，入住後）",
    min_value=0,
    value=2000,
    step=500
)

fixed_cost_annual = st.sidebar.number_input(
    "每年固定營運成本（萬元）",
    min_value=0,
    value=150,
    step=10
) * 10000

acquisition_cost = st.sidebar.number_input(
    "每位新客戶獲客成本 CAC（元）",
    min_value=0,
    value=5000,
    step=1000
)

annual_cost_saving = st.sidebar.number_input(
    "每年預估節省的營運成本（萬元）",
    min_value=0,
    value=0,
    step=10
) * 10000

st.sidebar.subheader("銀行端：AUM 由下而上設定")

reserve_initial = st.sidebar.number_input(
    "每位客戶入住時信託備用金（萬元）",
    min_value=0,
    value=300,
    step=50
) * 10000

sign_age_range = st.sidebar.slider(
    "目標客群簽約年齡區間（歲）",
    min_value=55,
    max_value=70,
    value=(55, 65),
    step=1
)
sign_age_min, sign_age_max = sign_age_range

dca_monthly = st.sidebar.number_input(
    "累積期每月定期定額投入（元／戶）",
    min_value=0,
    value=10000,
    step=1000
)

dca_return = st.sidebar.slider(
    "累積期資產年化報酬率（%）",
    min_value=0.0,
    max_value=8.0,
    value=3.0,
    step=0.5
) / 100

dca_fee_rate = st.sidebar.slider(
    "豐存股手續費率（占投入金額 %）",
    min_value=0.0,
    max_value=0.5,
    value=0.10,
    step=0.05
) / 100

dca_aum_fee_rate = st.sidebar.slider(
    "累積期資產通路收益率（%／年，占累積資產，預設 0）",
    min_value=0.0,
    max_value=1.5,
    value=0.0,
    step=0.1
) / 100

include_float = st.sidebar.checkbox(
    "納入租金過水短期停留資金（選用）",
    value=False
)

float_days = st.sidebar.slider(
    "租金平均停留天數",
    min_value=1,
    max_value=30,
    value=15,
    step=1,
    disabled=not include_float
)

float_spread = st.sidebar.slider(
    "停留資金存款利差（%）",
    min_value=0.0,
    max_value=2.0,
    value=0.5,
    step=0.1,
    disabled=not include_float
) / 100

st.sidebar.subheader("銀行端：獲客假設（自訂情境使用）")

custom_start_new = st.sidebar.slider(
    "第 1 年新增客戶數（戶）",
    min_value=0,
    max_value=100,
    value=10,
    step=1
)

custom_annual_add = st.sidebar.slider(
    "第 2 年起每年新增客戶數（戶）",
    min_value=0,
    max_value=200,
    value=30,
    step=5
)

custom_drop_rate = st.sidebar.slider(
    "每年客戶流失率（%）",
    min_value=0.0,
    max_value=20.0,
    value=5.0,
    step=0.5
) / 100

st.sidebar.caption(
    "初始投入 1,850 萬元來自企劃書預算。"
    "其他費率、客戶資產、營運成本及節省成本均須以實際資料驗證。"
    "入住時備用金 300 萬元與 Model A 的預設相同；"
    "入住後的備用金曲線直接由 Model A 的設定算出。"
)

# Model A 的設定，傳給 Model B 產生入住後備用金曲線
a_kwargs = dict(
    rent_monthly=rent_monthly,
    rent_growth=rent_growth,
    sc_monthly_fee=sc_monthly_fee,
    sc_growth=sc_growth,
    inflation=inflation,
    include_pension=include_pension,
    pension_monthly=pension_monthly,
    pension_start_age=pension_start_age,
    management_fee_rate=management_fee_rate,
    living_cost_monthly=living_cost_monthly,
    vacancy_months=vacancy_months,
    rent_drop_rate=rent_drop_rate,
    guarantee_enabled=guarantee_enabled,
    guarantee_monthly=guarantee_monthly,
    guarantee_term_years=guarantee_term_years
)

# Model B 共用設定（各情境與敏感度分析共用）
bank_kwargs = dict(
    initial_investment=initial_investment,
    trust_setup_fee=trust_setup_fee,
    trust_mgmt_fee_rate=trust_mgmt_fee_rate,
    agent_referral_fee=agent_referral_fee,
    fixed_cost_annual=fixed_cost_annual,
    annual_cost_saving=annual_cost_saving,
    acquisition_cost=acquisition_cost,
    sign_age_min=sign_age_min,
    sign_age_max=sign_age_max,
    dca_monthly=dca_monthly,
    dca_return=dca_return,
    dca_fee_rate=dca_fee_rate,
    dca_aum_fee_rate=dca_aum_fee_rate,
    reserve_initial=reserve_initial,
    include_float=include_float,
    float_days=float_days,
    float_spread=float_spread,
    a_kwargs=a_kwargs
)

# ============================================================
# 主畫面：兩個主要模型
# ============================================================
tab_a, tab_b = st.tabs([
    "Model A｜客戶退休可行性",
    "Model B｜銀行商業可行性"
])

# ============================================================
# Model A：區塊 1、2
# ============================================================
with tab_a:

    # --------------------------------------------------------
    # 區塊 1：退休現金流分析
    # --------------------------------------------------------
    st.header("區塊 1｜退休現金流分析")

    st.write(
        "以 70 歲入住養生村、模擬至 95 歲為基準，"
        "估算租金、勞保年金、生活支出及備用金變化。"
    )

    result_a = simulate_retirement(
        rent_monthly=rent_monthly,
        rent_growth=rent_growth,
        sc_monthly_fee=sc_monthly_fee,
        sc_growth=sc_growth,
        inflation=inflation,
        current_reserve=current_reserve,
        include_pension=include_pension,
        pension_monthly=pension_monthly,
        pension_start_age=pension_start_age,
        management_fee_rate=management_fee_rate,
        living_cost_monthly=living_cost_monthly,
        vacancy_months=vacancy_months,
        rent_drop_rate=rent_drop_rate,
        guarantee_enabled=guarantee_enabled,
        guarantee_monthly=guarantee_monthly,
        guarantee_term_years=guarantee_term_years
    )

    if result_a["first_gap_age"] is None:
        gap_status = "未出現缺口"
        gap_age_text = "95 歲前無缺口"
    else:
        gap_status = "出現缺口"
        gap_age_text = (
            f"{result_a['first_gap_age']:.1f} 歲"
        )

    k1, k2, k3, k4 = st.columns(4)

    k1.metric(
        "資金安全狀態",
        gap_status
    )

    k2.metric(
        "首次缺口年齡",
        gap_age_text
    )

    k3.metric(
        "累積未覆蓋缺口",
        money_wan(result_a["total_shortfall"])
    )

    k4.metric(
        "95 歲備用金餘額",
        money_wan(result_a["ending_reserve"])
    )

    st.caption(
        "未覆蓋缺口指當月現金流超過當時可用備用金的金額。"
        "若發生缺口，模型不會自動假設外部資金補入。"
    )

    # 退休備用金曲線
    fig_reserve = go.Figure()

    fig_reserve.add_trace(
        go.Scatter(
            x=result_a["age_axis"],
            y=result_a["reserve_fund"],
            mode="lines",
            name="備用金餘額",
            line=dict(width=3)
        )
    )

    if result_a["first_gap_age"] is not None:
        fig_reserve.add_vline(
            x=result_a["first_gap_age"],
            line_dash="dash",
            annotation_text="首次資金缺口"
        )

    fig_reserve.update_layout(
        title="退休備用金餘額預測",
        xaxis_title="年齡（歲）",
        yaxis_title="備用金餘額（元）",
        height=420,
        legend_title_text="指標"
    )

    st.plotly_chart(
        fig_reserve,
        use_container_width=True
    )

    # 收入與支出結構
    annual_rows = []

    for year in range(1, 26):
        start = (year - 1) * 12
        end = year * 12

        annual_rows.append({
            "年齡區間": f"{70 + year - 1}–{70 + year} 歲",
            "租金收入": result_a["rent_income"][start:end].sum(),
            "勞保年金": result_a["pension_income"][start:end].sum(),
            "包租代管費": result_a["management_fee"][start:end].sum(),
            "養生村費用": result_a["sc_expense"][start:end].sum(),
            "基本生活費": result_a["living_expense"][start:end].sum(),
            "年度淨現金流": result_a["net_cash_flow"][start:end].sum()
        })

    df_retirement = pd.DataFrame(annual_rows)

    fig_flow = go.Figure()

    fig_flow.add_trace(
        go.Bar(
            x=df_retirement["年齡區間"],
            y=df_retirement["租金收入"],
            name="租金收入"
        )
    )

    fig_flow.add_trace(
        go.Bar(
            x=df_retirement["年齡區間"],
            y=df_retirement["勞保年金"],
            name="勞保年金"
        )
    )

    fig_flow.add_trace(
        go.Bar(
            x=df_retirement["年齡區間"],
            y=-df_retirement["包租代管費"],
            name="包租代管費"
        )
    )

    fig_flow.add_trace(
        go.Bar(
            x=df_retirement["年齡區間"],
            y=-df_retirement["養生村費用"],
            name="養生村費用"
        )
    )

    fig_flow.add_trace(
        go.Bar(
            x=df_retirement["年齡區間"],
            y=-df_retirement["基本生活費"],
            name="基本生活費"
        )
    )

    fig_flow.add_trace(
        go.Scatter(
            x=df_retirement["年齡區間"],
            y=df_retirement["年度淨現金流"],
            name="年度淨現金流",
            mode="lines+markers",
            line=dict(width=3)
        )
    )

    fig_flow.add_hline(
        y=0,
        line_dash="dash",
        line_color="gray"
    )

    fig_flow.update_layout(
        title="退休收入與支出結構",
        xaxis_title="年齡區間",
        yaxis_title="金額（元／年）",
        barmode="relative",
        height=480
    )

    st.plotly_chart(
        fig_flow,
        use_container_width=True
    )

    with st.expander("查看退休現金流年度明細"):
        st.dataframe(
            df_retirement.style.format({
                "租金收入": "{:,.0f}",
                "勞保年金": "{:,.0f}",
                "包租代管費": "{:,.0f}",
                "養生村費用": "{:,.0f}",
                "基本生活費": "{:,.0f}",
                "年度淨現金流": "{:,.0f}"
            }),
            use_container_width=True
        )

    st.divider()

    # --------------------------------------------------------
    # 區塊 2：三重防護網壓力測試
    # --------------------------------------------------------
    st.header("區塊 2｜三重防護網壓力測試")

    st.write(
        "比較不同收入保護情境下的退休現金流，"
        "檢視保證租金、勞保年金與備用金的可能效果。"
    )

    scenario_definitions = [
        {
            "情境": "目前設定",
            "pension": include_pension,
            "rent_drop": rent_drop_rate,
            "guarantee": guarantee_enabled
        },
        {
            "情境": "不計勞保年金",
            "pension": False,
            "rent_drop": rent_drop_rate,
            "guarantee": guarantee_enabled
        },
        {
            "情境": "租金下降 20%，無保證租金",
            "pension": include_pension,
            "rent_drop": 0.20,
            "guarantee": False
        },
        {
            "情境": "保證租金契約情境",
            "pension": include_pension,
            "rent_drop": rent_drop_rate,
            "guarantee": True
        }
    ]

    scenario_results = []

    for scenario in scenario_definitions:
        r = simulate_retirement(
            rent_monthly=rent_monthly,
            rent_growth=rent_growth,
            sc_monthly_fee=sc_monthly_fee,
            sc_growth=sc_growth,
            inflation=inflation,
            current_reserve=current_reserve,
            include_pension=scenario["pension"],
            pension_monthly=pension_monthly,
            pension_start_age=pension_start_age,
            management_fee_rate=management_fee_rate,
            living_cost_monthly=living_cost_monthly,
            vacancy_months=vacancy_months,
            rent_drop_rate=scenario["rent_drop"],
            guarantee_enabled=scenario["guarantee"],
            guarantee_monthly=guarantee_monthly,
            guarantee_term_years=guarantee_term_years
        )

        scenario_results.append({
            "情境": scenario["情境"],
            "首次缺口年齡": (
                "未出現"
                if r["first_gap_age"] is None
                else f"{r['first_gap_age']:.1f} 歲"
            ),
            "累積未覆蓋缺口": r["total_shortfall"],
            "95 歲備用金": r["ending_reserve"],
            "避免缺口所需初始備用金": r["required_initial_reserve"]
        })

    df_scenarios = pd.DataFrame(scenario_results)

    st.dataframe(
        df_scenarios.style.format({
            "累積未覆蓋缺口": "{:,.0f}",
            "95 歲備用金": "{:,.0f}",
            "避免缺口所需初始備用金": "{:,.0f}"
        }),
        use_container_width=True
    )

    fig_scenarios = go.Figure()

    for scenario in scenario_definitions:
        r = simulate_retirement(
            rent_monthly=rent_monthly,
            rent_growth=rent_growth,
            sc_monthly_fee=sc_monthly_fee,
            sc_growth=sc_growth,
            inflation=inflation,
            current_reserve=current_reserve,
            include_pension=scenario["pension"],
            pension_monthly=pension_monthly,
            pension_start_age=pension_start_age,
            management_fee_rate=management_fee_rate,
            living_cost_monthly=living_cost_monthly,
            vacancy_months=vacancy_months,
            rent_drop_rate=scenario["rent_drop"],
            guarantee_enabled=scenario["guarantee"],
            guarantee_monthly=guarantee_monthly,
            guarantee_term_years=guarantee_term_years
        )

        fig_scenarios.add_trace(
            go.Scatter(
                x=r["age_axis"],
                y=r["reserve_fund"],
                mode="lines",
                name=scenario["情境"]
            )
        )

    fig_scenarios.update_layout(
        title="不同退休防護情境下的備用金變化",
        xaxis_title="年齡（歲）",
        yaxis_title="備用金餘額（元）",
        height=450
    )

    st.plotly_chart(
        fig_scenarios,
        use_container_width=True
    )

    st.info(
        "保證租金情境是契約假設模擬，不代表合作業者已承諾提供該金額。"
        "契約期限屆滿後，模型回到一般出租假設。"
    )

    # ========================================================
    # Model A 資料說明
    # ========================================================
    with st.expander("Model A：資料來源與假設說明"):
        st.markdown(
            """
            **企劃書已提供的基準**
            - 每月租金：32,000 元。
            - 養生村月費：25,000 元。
            - 模擬年齡：70 歲至 95 歲。
            - 勞保年金：企劃尚未提供個案核定金額，因此 19,200 元僅為可調整的示範假設。
            
            **尚待驗證的模型假設**
            - 租金成長率、養生村費用成長率及生活費通膨率。
            - 每年空租月份、租金下降幅度及包租代管管理費率。
            - 初始備用金及勞保年金領取年齡。
            - 保證租金契約金額、期限、調升條款、違約條件與保障範圍。
            
            **重要限制**
            - 此模型以固定月現金流假設推估，不是正式財務規劃或保證收益。
            - 保證租金的實際法律效果取決於契約條款與業者履約能力。
            - 租金及各項支出是否含稅、修繕、保險、仲介費與其他費用，仍須另行確認。
            """
        )


# ============================================================
# Model B：區塊 3、4
# ============================================================
with tab_b:

    st.header("區塊 3｜銀行獲利與信託資產管理規模")

    st.write(
        "AUM 由下而上計算：客戶依簽約年度與簽約年齡分群，"
        "累積期（簽約後至 70 歲）計入豐存股定期定額資產，"
        "70 歲入住後改計信託專戶備用金池（直接引用 Model A 的備用金曲線），"
        "並可選擇納入租金過水的短期停留資金。"
    )

    st.info(
        "本頁受兩類設定影響：左側「銀行端」參數，以及 Model A 的租金、養生村月費、"
        "勞保年金等設定（備用金池沿用 Model A 的現金流）。"
        "選「自訂情境」時，客戶成長隨「銀行端：獲客假設」滑桿即時變動；"
        "選保守／基準／樂觀則使用固定的預設獲客數。"
    )

    acquisition_scenario = st.radio(
        "選擇主要財務預測情境",
        [
            "保守情境",
            "基準情境",
            "樂觀情境",
            "自訂情境"
        ],
        index=3,
        horizontal=True
    )

    if acquisition_scenario == "保守情境":
        start_new, annual_add, drop_rate = 5, 10, 0.10
    elif acquisition_scenario == "樂觀情境":
        start_new, annual_add, drop_rate = 20, 60, 0.03
    elif acquisition_scenario == "自訂情境":
        start_new, annual_add, drop_rate = (
            custom_start_new, custom_annual_add, custom_drop_rate
        )
    else:
        start_new, annual_add, drop_rate = 10, 30, 0.05

    years = projection_years

    df_bank, break_even_year, break_even_text = build_bank_model(
        start_new=start_new,
        annual_add=annual_add,
        drop_rate=drop_rate,
        years=years,
        **bank_kwargs
    )

    last_year = df_bank.iloc[-1]

    final_customers = int(round(last_year["年底有效客戶數"]))
    final_aum = float(last_year["年底 AUM"])
    total_revenue_10y = float(df_bank["總收入"].sum())

    positive_years = df_bank[df_bank["年度淨損益"] > 0]
    if len(positive_years) > 0:
        operating_break_even_text = (
            f"第 {int(positive_years.iloc[0]['年度'])} 年"
        )
    else:
        operating_break_even_text = f"超過 {years} 年"

    if last_year["年底有效客戶數"] > 0:
        retired_share = (
            last_year["年底已入住客戶"] / last_year["年底有效客戶數"]
        )
    else:
        retired_share = 0.0

    st.caption(
        f"目前套用：{acquisition_scenario}｜第 1 年新增 {start_new:g} 戶、"
        f"之後每年新增 {annual_add:g} 戶、年流失率 {drop_rate * 100:.1f}%｜"
        f"客群簽約年齡 {sign_age_min}–{sign_age_max} 歲｜"
        f"累積期每月投入 {dca_monthly:,.0f} 元｜"
        f"入住時備用金 {reserve_initial / 10000:,.0f} 萬元"
    )

    row1_left, row1_right = st.columns(2)
    row2_left, row2_right = st.columns(2)
    row3_left, row3_right = st.columns(2)
    row4_left, row4_right = st.columns(2)

    row1_left.metric(
        f"第 {years} 年有效客戶",
        f"{final_customers:,} 戶"
    )

    row1_right.metric(
        f"第 {years} 年底 AUM",
        money_auto(final_aum)
    )

    row2_left.metric(
        f"{years} 年累積收入",
        money_auto(total_revenue_10y)
    )

    row2_right.metric(
        "累積現金流回收初始投入",
        break_even_text
    )

    row3_left.metric(
        "年度營運損益轉正",
        operating_break_even_text
    )

    row3_right.metric(
        f"第 {years} 年收入／平均 AUM",
        f"{last_year['收入／平均 AUM（bps）']:,.1f} bps"
    )

    row4_left.metric(
        f"第 {years} 年每戶平均年收入",
        f"{last_year['每戶平均年收入']:,.0f} 元"
    )

    row4_right.metric(
        f"第 {years} 年底已入住客戶占比",
        f"{retired_share * 100:.1f}%"
    )

    if final_aum > 0:
        st.caption(
            f"第 {years} 年底 AUM 組成："
            f"豐存股累積資產 {last_year['豐存股累積資產'] / final_aum * 100:.1f}%｜"
            f"信託備用金池 {last_year['信託備用金池'] / final_aum * 100:.1f}%｜"
            f"租金過水資金 {last_year['租金過水資金'] / final_aum * 100:.1f}%"
        )

    st.caption(
        "「年度營運損益轉正」指單一年度收入大於當年成本；"
        "「累積現金流回收初始投入」指累積現金流扣除初始投入後轉正，兩者不是同一件事。"
    )

    # AUM 組成（堆疊）
    fig_aum = go.Figure()

    fig_aum.add_trace(
        go.Bar(
            x=df_bank["年度"],
            y=df_bank["豐存股累積資產"],
            name="豐存股累積資產（累積期）"
        )
    )

    fig_aum.add_trace(
        go.Bar(
            x=df_bank["年度"],
            y=df_bank["信託備用金池"],
            name="信託備用金池（入住後，引用 Model A）"
        )
    )

    fig_aum.add_trace(
        go.Bar(
            x=df_bank["年度"],
            y=df_bank["租金過水資金"],
            name="租金過水資金（選用）"
        )
    )

    fig_aum.update_layout(
        title="年底 AUM 組成與成長預測",
        xaxis_title="專案年度",
        yaxis_title="AUM（元）",
        barmode="stack",
        height=420
    )

    st.plotly_chart(
        fig_aum,
        use_container_width=True
    )

    # 客戶階段結構
    fig_phase = go.Figure()

    fig_phase.add_trace(
        go.Bar(
            x=df_bank["年度"],
            y=df_bank["年底累積期客戶"],
            name="累積期客戶（尚未入住）"
        )
    )

    fig_phase.add_trace(
        go.Bar(
            x=df_bank["年度"],
            y=df_bank["年底已入住客戶"],
            name="已入住客戶（備用金池 + 包租轉介）"
        )
    )

    fig_phase.update_layout(
        title="年底客戶所處階段",
        xaxis_title="專案年度",
        yaxis_title="客戶數（戶）",
        barmode="stack",
        height=380
    )

    st.plotly_chart(
        fig_phase,
        use_container_width=True
    )

    # 單戶 AUM 生命週期
    example_sign_age = int(round((sign_age_min + sign_age_max) / 2))

    life_ages, life_dca, life_pool, life_float = lifecycle_curve(
        example_sign_age,
        dca_monthly,
        dca_return,
        reserve_initial,
        include_float,
        float_days,
        a_kwargs
    )

    fig_life = go.Figure()

    fig_life.add_trace(
        go.Scatter(
            x=life_ages,
            y=life_dca,
            mode="lines",
            name="豐存股累積資產",
            stackgroup="one"
        )
    )

    fig_life.add_trace(
        go.Scatter(
            x=life_ages,
            y=life_pool,
            mode="lines",
            name="信託備用金池（Model A）",
            stackgroup="one"
        )
    )

    fig_life.add_trace(
        go.Scatter(
            x=life_ages,
            y=life_float,
            mode="lines",
            name="租金過水資金",
            stackgroup="one"
        )
    )

    fig_life.add_vline(
        x=MOVE_IN_AGE,
        line_dash="dash",
        annotation_text="70 歲入住：資產轉入信託專戶"
    )

    fig_life.update_layout(
        title=f"單一客戶的 AUM 生命週期（{example_sign_age} 歲簽約為例）",
        xaxis_title="年齡（歲）",
        yaxis_title="該客戶 AUM（元）",
        height=420
    )

    st.plotly_chart(
        fig_life,
        use_container_width=True
    )

    st.caption(
        "入住時，累積期資產與客戶其他存款轉入信託專戶，"
        "專戶起始金額取「設定的入住備用金」與「累積資產」較大者，避免重複計算。"
        "70 歲後的曲線與 Model A 的備用金餘額一致，備用金耗盡後 AUM 歸零。"
    )

    # 收入來源拆解
    fig_revenue = go.Figure()

    revenue_columns = [
        "信託簽約費",
        "信託管理費",
        "豐存股手續費",
        "累積期資產通路收益",
        "包租代管轉介收入",
        "租金過水利差收入"
    ]

    for column in revenue_columns:
        fig_revenue.add_trace(
            go.Bar(
                x=df_bank["年度"],
                y=df_bank[column],
                name=column
            )
        )

    fig_revenue.update_layout(
        title="銀行年度收入來源拆解",
        xaxis_title="專案年度",
        yaxis_title="收入（元）",
        barmode="stack",
        height=420
    )

    st.plotly_chart(
        fig_revenue,
        use_container_width=True
    )

    # 年度損益與累積現金流
    fig_profit = go.Figure()

    fig_profit.add_trace(
        go.Bar(
            x=df_bank["年度"],
            y=df_bank["年度淨損益"],
            name="年度淨損益"
        )
    )

    fig_profit.add_trace(
        go.Scatter(
            x=df_bank["年度"],
            y=df_bank["累積現金流"],
            mode="lines+markers",
            name="扣除初始投入後的累積現金流",
            line=dict(width=3)
        )
    )

    fig_profit.add_hline(
        y=0,
        line_dash="dash",
        line_color="gray"
    )

    fig_profit.update_layout(
        title="銀行年度損益與投資回收",
        xaxis_title="專案年度",
        yaxis_title="金額（元）",
        height=450
    )

    st.plotly_chart(
        fig_profit,
        use_container_width=True
    )

    st.subheader(f"銀行端 {years} 年財務預測")

    with st.expander("查看完整財務表格", expanded=True):
        st.dataframe(
            df_bank.style.format({
                "流失客戶數": "{:,.1f}",
                "年底有效客戶數": "{:,.1f}",
                "平均有效客戶數": "{:,.1f}",
                "年底累積期客戶": "{:,.1f}",
                "年底已入住客戶": "{:,.1f}",
                "年底 AUM": "{:,.0f}",
                "豐存股累積資產": "{:,.0f}",
                "信託備用金池": "{:,.0f}",
                "租金過水資金": "{:,.0f}",
                "平均 AUM": "{:,.0f}",
                "信託簽約費": "{:,.0f}",
                "信託管理費": "{:,.0f}",
                "豐存股手續費": "{:,.0f}",
                "累積期資產通路收益": "{:,.0f}",
                "包租代管轉介收入": "{:,.0f}",
                "租金過水利差收入": "{:,.0f}",
                "總收入": "{:,.0f}",
                "年度固定成本": "{:,.0f}",
                "獲客成本": "{:,.0f}",
                "假設節省成本": "{:,.0f}",
                "年度淨損益": "{:,.0f}",
                "累積現金流": "{:,.0f}",
                "收入／平均 AUM（bps）": "{:,.1f}",
                "每戶平均年收入": "{:,.0f}"
            }),
            use_container_width=True
        )

    st.divider()

    # --------------------------------------------------------
    # 區塊 4：情境與敏感度分析
    # --------------------------------------------------------
    st.header("區塊 4｜獲客情境與財務敏感度分析")

    st.write(
        "比較不同獲客成長速度下的客戶規模、AUM、"
        "累積現金流與投資回收年限，並檢視銀行最在意的收益驅動因子。"
    )

    sensitivity_format = {
        f"第 {years} 年底 AUM（億元）": "{:,.2f}",
        f"{years} 年累積收入（萬元）": "{:,.0f}",
        f"第 {years} 年累積現金流（萬元）": "{:,.0f}"
    }

    bank_scenarios = [
        {
            "名稱": "保守情境",
            "start_new": 5,
            "annual_add": 10,
            "drop_rate": 0.10
        },
        {
            "名稱": "基準情境",
            "start_new": 10,
            "annual_add": 30,
            "drop_rate": 0.05
        },
        {
            "名稱": "樂觀情境",
            "start_new": 20,
            "annual_add": 60,
            "drop_rate": 0.03
        },
        {
            "名稱": "自訂情境",
            "start_new": custom_start_new,
            "annual_add": custom_annual_add,
            "drop_rate": custom_drop_rate
        }
    ]

    sensitivity_results = []
    sensitivity_models = {}

    for scenario in bank_scenarios:
        model, be_year, be_text = build_bank_model(
            start_new=scenario["start_new"],
            annual_add=scenario["annual_add"],
            drop_rate=scenario["drop_rate"],
            years=years,
            **bank_kwargs
        )

        sensitivity_models[scenario["名稱"]] = model

        sensitivity_results.append({
            "情境": scenario["名稱"],
            **bank_summary_row(model, be_text)
        })

    df_sensitivity = pd.DataFrame(sensitivity_results)

    st.dataframe(
        df_sensitivity.style.format(sensitivity_format),
        use_container_width=True
    )

    fig_sensitivity = go.Figure()

    for scenario_name, model in sensitivity_models.items():
        fig_sensitivity.add_trace(
            go.Scatter(
                x=model["年度"],
                y=model["累積現金流"],
                mode="lines+markers",
                name=scenario_name
            )
        )

    fig_sensitivity.add_hline(
        y=0,
        line_dash="dash",
        line_color="gray"
    )

    fig_sensitivity.update_layout(
        title="不同獲客情境下的累積現金流比較",
        xaxis_title="專案年度",
        yaxis_title="累積現金流（元）",
        height=450
    )

    st.plotly_chart(
        fig_sensitivity,
        use_container_width=True
    )

    def run_variant(label_name, label_value, **override):
        """以目前選定的獲客情境為基礎，只改變指定參數。"""
        variant_model, _, variant_be_text = build_bank_model(
            start_new=start_new,
            annual_add=annual_add,
            drop_rate=drop_rate,
            years=years,
            **{**bank_kwargs, **override}
        )

        return {
            label_name: label_value,
            **bank_summary_row(variant_model, variant_be_text)
        }

    # 管理費率敏感度分析
    st.subheader("信託管理費率敏感度分析")

    fee_rates = [0.2, 0.3, 0.5, 0.7, 1.0]

    df_fee_sensitivity = pd.DataFrame([
        run_variant(
            "信託年管理費率",
            f"{fee_percent:.1f}%",
            trust_mgmt_fee_rate=fee_percent / 100
        )
        for fee_percent in fee_rates
    ])

    st.dataframe(
        df_fee_sensitivity.style.format(sensitivity_format),
        use_container_width=True
    )

    # 入住備用金敏感度分析
    st.subheader("入住時信託備用金敏感度分析")

    reserve_options_wan = [200, 300, 500, 800]

    df_reserve_sensitivity = pd.DataFrame([
        run_variant(
            "入住時備用金",
            f"{reserve_wan:,} 萬元",
            reserve_initial=reserve_wan * 10000
        )
        for reserve_wan in reserve_options_wan
    ])

    st.dataframe(
        df_reserve_sensitivity.style.format(sensitivity_format),
        use_container_width=True
    )

    # 客群簽約年齡敏感度分析
    st.subheader("目標客群簽約年齡敏感度分析")

    age_options = [(55, 65), (58, 65), (60, 65), (62, 67), (65, 70)]

    df_age_sensitivity = pd.DataFrame([
        run_variant(
            "簽約年齡區間",
            f"{age_low}–{age_high} 歲",
            sign_age_min=age_low,
            sign_age_max=age_high
        )
        for age_low, age_high in age_options
    ])

    st.dataframe(
        df_age_sensitivity.style.format(sensitivity_format),
        use_container_width=True
    )

    # 累積期月投入敏感度分析
    st.subheader("累積期每月定期定額投入敏感度分析")

    dca_options = [0, 5000, 10000, 20000, 30000]

    df_dca_sensitivity = pd.DataFrame([
        run_variant(
            "每月定期定額（元／戶）",
            f"{dca_value:,}",
            dca_monthly=dca_value
        )
        for dca_value in dca_options
    ])

    st.dataframe(
        df_dca_sensitivity.style.format(sensitivity_format),
        use_container_width=True
    )

    st.caption(
        "以上敏感度分析皆以目前選定的獲客情境為基礎，"
        "每次只改變表中標示的那一個參數，其餘維持左側目前設定。"
    )

    # ========================================================
    # Model B 資料說明
    # ========================================================
    with st.expander("Model B：資料來源與假設說明"):
        st.markdown(
            """
            **企劃書已提供的資料**
            - 初始專案預算：1,850 萬元。
            - 預計收入類型：信託簽約費、信託管理費、包租代管轉介收入。
            - 預期效益方向：長期 AUM 沉澱、持續性管理費收入及數位流程降低成本。
            - 目標客群：55–65 歲有房的預備退休族。

            **AUM 由下而上的定義**
            - 客戶依簽約年度與簽約年齡分群；簽約年齡在設定區間內平均分佈，假設每年年中簽約。
            - 累積期（簽約後至 70 歲）：豐存股定期定額累積資產，以「每月投入」與「年化報酬率」計算。
            - 入住後（70–95 歲）：信託專戶備用金池，直接引用 Model A 的備用金曲線；
              Model A 的租金、養生村月費、勞保年金等設定會連動影響這一塊。
            - 入住時專戶起始金額 = max（設定的入住備用金，累積資產），累積資產於入住時轉入，不重複計算。
            - 租金過水資金（選用）：租金流入信託專戶到支付養生村費用之間的平均停留資金。
            - 客戶流失時，其資產一併離開。備用金耗盡後，該客戶備用金池 AUM 歸零。
            - 預測年數可在左側調整（5–25 年）；入住後的收入集中在後段，年數太短會低估長期收益。
            - 以上 AUM 是模型推估，不是已取得的客戶資產，也不是租賃房屋的市值。

            **收入與成本**
            - 收入：信託簽約費、信託管理費（計於備用金池）、豐存股手續費（計於累積期投入金額）、
              累積期資產通路收益（預設為 0，需有商品條件才設定）、
              包租代管轉介收入（入住後）、租金過水利差收入（選用）。
            - 成本：每年固定營運成本、新客戶獲客成本 CAC、（假設的）節省成本。
            - 「年度營運損益轉正」與「累積現金流回收初始投入」是兩個不同指標。

            **目前尚未取得正式數據的假設**
            - 每年新增客戶數、客戶流失率與獲客成長速度、獲客成本。
            - 簽約年齡分佈、每月定期定額投入金額、累積期資產報酬率。
            - 簽約費、管理費率、豐存股手續費率、累積期資產通路收益率、轉介收入、存款利差。
            - 每年固定營運成本及自動化所節省的成本。

            **未納入與限制**
            - 未納入存款利差（備用金池本身）、金流劃撥手續費等沒有計算基礎的收入。
            - 「每年節省成本」預設為零，必須有自動化前後的人工作業成本資料才能估算。
            - 單戶備用金曲線採 Model A 的固定現金流假設；各客戶使用同一組租金與費用條件。
            - 回本時間是依模型假設推估，不是獲利保證；尚未計入稅負、資金時間價值或未列出的費用。
            """
        )

# ============================================================
# 全站資料透明度說明
# ============================================================
st.divider()

with st.expander("資料狀態與模型使用限制"):
    st.markdown(
        """
        **企劃書已提供**
        - 客戶端基準租金 32,000 元／月及養生村月費 25,000 元／月。
        - 初始專案預算 1,850 萬元。
        - 預計合作方向、信託服務及收入來源。
        
        **模型示範假設**
        - 勞保年金 19,200 元／月。
        - 每月定期定額投入、簽約年齡分佈、客戶成長率、管理費率、獲客成本、固定成本與成本節省。
        - 空租月份、租金成長、費用成長及保證租金契約條件。
        
        正式競賽版本應在取得官方統計、合作業者報價、信託商品條件及銀行內部成本估算後，
        更新上述假設。模型輸出只反映輸入條件，不代表永豐銀行或合作業者已承諾相關服務。
        """
    )