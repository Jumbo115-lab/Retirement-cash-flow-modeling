import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from functools import lru_cache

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
# 共用工具：金額格式與時間軸
# ============================================================
MOVE_IN_AGE = 70      # 入住養生村年齡（Model A 與 Model B 共用）
MODEL_END_AGE = 95    # 模擬終止年齡


def money(value):
    return f"${value:,.0f}"


def money_wan(value):
    return f"{value / 10000:,.1f} 萬元"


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


# ============================================================
# Model A 工具：退休現金流模擬
# ============================================================
def _simulate_core(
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
    guarantee_enabled,
    guarantee_monthly,
    guarantee_term_years,
    guarantee_default_start_month,
    guarantee_default_months,
    pre_years,
    rent_aging_discount,
    house_rented,
    repair_monthly,
    property_tax_monthly,
    rental_tax_rate,
    medical_monthly,
    medical_growth,
    care_extra_monthly,
    care_extra_start_age,
    care_growth,
    big_medical_cost,
    big_medical_age,
    reserve_return,
    months
):
    """逐月滾動現金流與備用金。回傳各項逐月序列。"""

    age_axis = MOVE_IN_AGE + np.arange(months) / 12

    series_names = [
        "net_cash_flow", "reserve_fund", "shortfall", "rent_income",
        "pension_income", "sc_expense", "living_expense", "management_fee",
        "landlord_cost", "health_expense"
    ]
    s = {name: np.zeros(months) for name in series_names}

    monthly_reserve_return = (1 + reserve_return) ** (1 / 12) - 1
    big_event_month = int(round((big_medical_age - MOVE_IN_AGE) * 12))

    reserve = float(current_reserve)

    for m in range(months):
        year = m // 12
        age_now = MOVE_IN_AGE + m / 12

        # 價格基準：pre_years 為「現價」到入住日之間已經過的年數
        t = pre_years + year

        contract_active = (
            guarantee_enabled
            and house_rented
            and year < guarantee_term_years
        )

        if not house_rented:
            gross_rent = 0.0
        elif contract_active:
            # 契約期限內：採用保證租金（名目固定，不假設自動調升）
            in_default_window = (
                guarantee_default_months > 0
                and guarantee_default_start_month
                <= m
                < guarantee_default_start_month + guarantee_default_months
            )
            gross_rent = 0.0 if in_default_window else guarantee_monthly
        else:
            # 一般出租：租金成長、屋齡折減、租金下降及空租
            effective_rent = (
                rent_monthly
                * ((1 + rent_growth) ** t)
                * ((1 - rent_aging_discount) ** t)
                * (1 - rent_drop_rate)
            )
            gross_rent = (
                effective_rent * (12 - vacancy_months) / 12
            )

        management_fee = gross_rent * management_fee_rate

        # 房東成本：修繕、房屋稅與地價稅、租金所得稅（出租期間才發生）
        if house_rented:
            landlord_cost = (
                repair_monthly * ((1 + inflation) ** t)
                + property_tax_monthly * ((1 + inflation) ** t)
                + gross_rent * rental_tax_rate
            )
        else:
            landlord_cost = 0.0

        sc_expense = sc_monthly_fee * ((1 + sc_growth) ** t)
        living_expense = living_cost_monthly * ((1 + inflation) ** t)

        # 醫療與失能：一般醫療、失能照護加價、一次性大額醫療事件
        health_expense = medical_monthly * ((1 + medical_growth) ** t)

        if care_extra_monthly > 0 and age_now >= care_extra_start_age:
            health_expense += care_extra_monthly * ((1 + care_growth) ** t)

        if big_medical_cost > 0 and m == big_event_month:
            health_expense += big_medical_cost * ((1 + medical_growth) ** t)

        if include_pension and age_now >= pension_start_age:
            pension_income = pension_monthly
        else:
            pension_income = 0.0

        monthly_flow = (
            gross_rent
            - management_fee
            - landlord_cost
            - sc_expense
            - living_expense
            - health_expense
            + pension_income
        )

        s["net_cash_flow"][m] = monthly_flow
        s["rent_income"][m] = gross_rent
        s["management_fee"][m] = management_fee
        s["landlord_cost"][m] = landlord_cost
        s["sc_expense"][m] = sc_expense
        s["living_expense"][m] = living_expense
        s["health_expense"][m] = health_expense
        s["pension_income"][m] = pension_income

        balance_before_floor = (
            reserve * (1 + monthly_reserve_return) + monthly_flow
        )

        # 備用金最低為零；不足的部分記錄為資金缺口
        s["reserve_fund"][m] = max(0.0, balance_before_floor)

        if balance_before_floor < 0:
            s["shortfall"][m] = -balance_before_floor

        reserve = s["reserve_fund"][m]

    s["age_axis"] = age_axis
    return s


@lru_cache(maxsize=4096)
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
    guarantee_default_start_month=0,
    guarantee_default_months=0,
    pre_years=0.0,
    rent_aging_discount=0.0,
    house_rented=True,
    repair_monthly=0.0,
    property_tax_monthly=0.0,
    rental_tax_rate=0.0,
    medical_monthly=0.0,
    medical_growth=0.0,
    care_extra_monthly=0.0,
    care_extra_start_age=85,
    care_growth=0.0,
    big_medical_cost=0.0,
    big_medical_age=80,
    reserve_return=0.0,
    months=300
):
    """
    模擬 70 歲至 95 歲的退休現金流（回傳結果有快取，請勿修改回傳的陣列）。

    金額基準：
    - pre_years = 0：所有金額視為「入住日」的價格。
    - pre_years > 0：所有金額視為「簽約當下」的現價，
      在入住前已依各自成長率成長 pre_years 年。

    保證租金：
    - 只在啟用契約情境且尚未超過契約期限時生效，金額為名目固定值。
    - 可模擬業者在契約期內中斷給付若干個月（違約情境）。
    - 契約到期後回到一般出租情境。

    房東成本與醫療：
    - 修繕、房屋稅與地價稅隨一般通膨；租金所得稅依租金收入比例。
    - 醫療費用的成長率可高於一般通膨；失能照護加價自指定年齡起算。

    注意：
    - 管理費率、空租月份、租金下降比例等均為模型假設。
    - shortfall 是當月現金流超過可用備用金後的未覆蓋缺口。
    """

    core_args = dict(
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
        guarantee_term_years=guarantee_term_years,
        guarantee_default_start_month=guarantee_default_start_month,
        guarantee_default_months=guarantee_default_months,
        pre_years=pre_years,
        rent_aging_discount=rent_aging_discount,
        house_rented=house_rented,
        repair_monthly=repair_monthly,
        property_tax_monthly=property_tax_monthly,
        rental_tax_rate=rental_tax_rate,
        medical_monthly=medical_monthly,
        medical_growth=medical_growth,
        care_extra_monthly=care_extra_monthly,
        care_extra_start_age=care_extra_start_age,
        care_growth=care_growth,
        big_medical_cost=big_medical_cost,
        big_medical_age=big_medical_age,
        reserve_return=reserve_return,
        months=months
    )

    result = _simulate_core(current_reserve=current_reserve, **core_args)

    cumulative_flow = np.cumsum(result["net_cash_flow"])

    # 避免整個模擬期間出現未覆蓋缺口所需的最低初始備用金
    required_zero_return = max(0.0, -float(cumulative_flow.min()))

    if reserve_return == 0:
        required_initial_reserve = required_zero_return
    else:
        # 備用金有報酬時，以二分法求最低初始備用金
        low, high = 0.0, required_zero_return

        for _ in range(40):
            mid = (low + high) / 2
            trial = _simulate_core(current_reserve=mid, **core_args)

            if trial["shortfall"].sum() > 1e-6:
                low = mid
            else:
                high = mid

            if high - low < 1.0:
                break

        required_initial_reserve = high

    shortfall = result["shortfall"]
    gap_indices = np.where(shortfall > 0)[0]

    if len(gap_indices) > 0:
        first_gap_age = float(result["age_axis"][gap_indices[0]])
        first_gap_month = int(gap_indices[0] + 1)
    else:
        first_gap_age = None
        first_gap_month = None

    return {
        "age_axis": result["age_axis"],
        "net_cash_flow": result["net_cash_flow"],
        "reserve_fund": result["reserve_fund"],
        "shortfall": shortfall,
        "rent_income": result["rent_income"],
        "pension_income": result["pension_income"],
        "sc_expense": result["sc_expense"],
        "living_expense": result["living_expense"],
        "management_fee": result["management_fee"],
        "landlord_cost": result["landlord_cost"],
        "health_expense": result["health_expense"],
        "required_initial_reserve": required_initial_reserve,
        "total_shortfall": float(shortfall.sum()),
        "first_gap_age": first_gap_age,
        "first_gap_month": first_gap_month,
        "ending_reserve": float(result["reserve_fund"][-1]),
        "months": months
    }


def resolve_a_kwargs(a_base, pre_years):
    """
    把側邊欄的 Model A 設定換算成 simulate_retirement 的參數。

    保證租金 = 入住日市場租金 × 保證比例（折價），契約期間名目固定。
    入住日市場租金 = 現價租金 × (1 + 租金成長) × (1 − 屋齡折減) 的 pre_years 次方。
    """
    kwargs = dict(a_base)
    guarantee_ratio = kwargs.pop("guarantee_ratio")

    rent_at_move_in = kwargs["rent_monthly"] * (
        ((1 + kwargs["rent_growth"]) * (1 - kwargs["rent_aging_discount"]))
        ** pre_years
    )

    kwargs["guarantee_monthly"] = rent_at_move_in * guarantee_ratio
    kwargs["pre_years"] = pre_years

    return kwargs


# ============================================================
# Model B 工具：銀行端財務模型（AUM 由下而上計算）
# ============================================================
def build_reserve_curves(
    sign_ages,
    dca_monthly,
    dca_return,
    other_savings,
    a_base,
    price_basis_current
):
    """
    為每個簽約年齡取得「70 歲入住後」的信託備用金曲線，直接呼叫 Model A。

    - 入住時信託專戶資產 = 其他存款 + 累積期定期定額累積到 70 歲的金額。
    - 價格基準與 Model A 相同：現價基準時，不同簽約年齡的客戶
      在入住前經歷的物價成長年數不同。
    """
    curve_of_age = {}

    for a0 in sign_ages:
        years_to_move_in = MOVE_IN_AGE - a0

        pool_initial = other_savings + float(
            dca_balance(dca_monthly, dca_return, years_to_move_in)
        )
        pool_initial = round(pool_initial, -2)

        pre_years = years_to_move_in if price_basis_current else 0

        result = simulate_retirement(
            current_reserve=pool_initial,
            **resolve_a_kwargs(a_base, pre_years)
        )

        curve_of_age[a0] = {
            "x": np.concatenate((
                [float(MOVE_IN_AGE)],
                result["age_axis"] + 1 / 12
            )),
            "pool": np.concatenate((
                [pool_initial],
                result["reserve_fund"]
            )),
            "rent": np.concatenate((
                [result["rent_income"][0]],
                result["rent_income"]
            )),
            "pool_initial": pool_initial
        }

    return curve_of_age


def customer_lifecycle(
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


def build_bank_model(
    start_new,
    annual_add,
    drop_rate,
    years,
    initial_investment,
    dev_years,
    discount_rate,
    trust_setup_fee,
    setup_fee_discount,
    trust_mgmt_fee_rate,
    pool_spread,
    agent_referral_fee,
    transfers_per_month,
    transfer_fee,
    fixed_cost_annual,
    service_cost_per_customer,
    annual_cost_saving,
    acquisition_cost,
    activation_rate,
    sign_age_min,
    sign_age_max,
    dca_monthly,
    dca_return,
    dca_fee_rate,
    dca_aum_fee_rate,
    other_savings,
    include_float,
    float_days,
    float_spread,
    a_base,
    price_basis_current
):
    """
    以客戶簽約年度分群（cohort）建立銀行端模型。

    客戶結構：
    - 每年新增「簽約」戶數；其中 activation_rate 比例會實際啟動
      （開戶、入金、開始定期定額），只有啟動戶才有 AUM 與收入。
    - 簽約年齡在區間內平均分佈（每個年齡一組），假設每年年中簽約。
    - 啟動戶簽約當年不流失，之後每年依流失率減少。
    - 年底有效客戶數 = 年初既有 + 新啟動 − 流失，指的是「啟動戶」。

    AUM：
    - 累積期（簽約後至 70 歲前）：豐存股定期定額累積資產。
    - 入住後（70–95 歲）：信託備用金池（引用 Model A）＋租金過水資金（選用）。
    - 年底 AUM 以年底客戶計算；平均 AUM 以年初與年底平均計算，收入依平均 AUM 估算。

    收入：簽約費（啟動戶、可打折）、信託管理費與存款利差（備用金池）、
    豐存股手續費與通路收益、包租代管轉介、金流劃撥手續費、租金過水利差。

    成本：每年固定營運成本、新簽約戶獲客成本、每戶年服務成本；
    初始投入依 dev_years 分年支出，並計算折現後的 NPV。
    """

    sign_ages = list(range(int(sign_age_min), int(sign_age_max) + 1))
    share = 1.0 / len(sign_ages)

    curve_of_age = build_reserve_curves(
        sign_ages, dca_monthly, dca_return, other_savings,
        a_base, price_basis_current
    )

    Y = int(years)
    project_years = np.arange(1, Y + 1)

    signups_by_year = np.array(
        [start_new if y == 1 else annual_add for y in project_years],
        dtype=float
    )

    # 矩陣：列＝專案年度，欄＝簽約年度（cohort）
    year_grid = project_years[:, None]
    cohort_grid = project_years[None, :]
    gap = year_grid - cohort_grid
    valid = gap >= 0

    activated = signups_by_year[None, :] * activation_rate

    survivors_end = np.where(
        valid,
        activated * (1 - drop_rate) ** np.maximum(gap, 0),
        0.0
    )
    survivors_start = np.where(
        valid & (gap >= 1),
        activated * (1 - drop_rate) ** np.maximum(gap - 1, 0),
        0.0
    )
    survivors_avg = (survivors_start + survivors_end) / 2

    # 年中簽約：年底時已簽約 gap + 0.5 年；年初為 gap − 0.5 年（簽約當年為 0）
    tenure_end = np.where(valid, gap + 0.5, 0.0)
    tenure_start = np.maximum(tenure_end - 1.0, 0.0)

    tenure_grid = np.arange(0.0, Y + 1.5, 1 / 12)

    end_dca = np.zeros(Y)
    end_pool = np.zeros(Y)
    end_float = np.zeros(Y)
    avg_dca = np.zeros(Y)
    avg_pool = np.zeros(Y)
    avg_float = np.zeros(Y)
    end_accumulating = np.zeros(Y)
    end_retired = np.zeros(Y)
    accumulating_customer_months = np.zeros(Y)
    retired_average_customers = np.zeros(Y)

    for a0 in sign_ages:
        curve = curve_of_age[a0]

        dca_g, pool_g, float_g = customer_lifecycle(
            a0 + tenure_grid, tenure_grid, curve,
            dca_monthly, dca_return, include_float, float_days
        )

        d_end = np.interp(tenure_end, tenure_grid, dca_g)
        p_end = np.interp(tenure_end, tenure_grid, pool_g)
        f_end = np.interp(tenure_end, tenure_grid, float_g)
        d_start = np.interp(tenure_start, tenure_grid, dca_g)
        p_start = np.interp(tenure_start, tenure_grid, pool_g)
        f_start = np.interp(tenure_start, tenure_grid, float_g)

        s_end = survivors_end * share
        s_start = survivors_start * share
        s_avg = survivors_avg * share

        end_dca += (s_end * d_end).sum(axis=1)
        end_pool += (s_end * p_end).sum(axis=1)
        end_float += (s_end * f_end).sum(axis=1)

        avg_dca += ((s_start * d_start + s_end * d_end) / 2).sum(axis=1)
        avg_pool += ((s_start * p_start + s_end * p_end) / 2).sum(axis=1)
        avg_float += ((s_start * f_start + s_end * f_end) / 2).sum(axis=1)

        age_end = a0 + tenure_end
        age_start = a0 + tenure_start

        end_accumulating += (s_end * (age_end < MOVE_IN_AGE)).sum(axis=1)
        end_retired += (s_end * (age_end >= MOVE_IN_AGE)).sum(axis=1)

        # 當年度處於累積期的比例（客戶可能在年內跨過 70 歲）
        span = np.maximum(tenure_end - tenure_start, 1e-9)
        accumulating_fraction = np.where(
            valid,
            np.clip((MOVE_IN_AGE - age_start) / span, 0.0, 1.0),
            0.0
        )

        accumulating_customer_months += (
            s_avg * 12 * accumulating_fraction
        ).sum(axis=1)
        retired_average_customers += (
            s_avg * (1 - accumulating_fraction)
        ).sum(axis=1)

    ending_customers = survivors_end.sum(axis=1)
    previous_end = np.concatenate(([0.0], ending_customers[:-1]))
    lost_customers = previous_end * drop_rate
    average_customers = (previous_end + ending_customers) / 2

    new_customers = signups_by_year
    new_activated = signups_by_year * activation_rate

    ending_aum = end_dca + end_pool + end_float
    average_aum = avg_dca + avg_pool + avg_float

    setup_revenue = new_activated * trust_setup_fee * (1 - setup_fee_discount)
    management_revenue = avg_pool * trust_mgmt_fee_rate
    spread_revenue = avg_pool * pool_spread
    dca_fee_revenue = dca_fee_rate * dca_monthly * accumulating_customer_months
    dca_aum_revenue = avg_dca * dca_aum_fee_rate
    referral_revenue = agent_referral_fee * retired_average_customers
    transfer_revenue = (
        retired_average_customers * 12 * transfers_per_month * transfer_fee
    )
    float_revenue = avg_float * float_spread

    total_revenue = (
        setup_revenue
        + management_revenue
        + spread_revenue
        + dca_fee_revenue
        + dca_aum_revenue
        + referral_revenue
        + transfer_revenue
        + float_revenue
    )

    acquisition_total = new_customers * acquisition_cost
    service_total = average_customers * service_cost_per_customer
    fixed_total = np.full(Y, float(fixed_cost_annual))
    saving_total = np.full(Y, float(annual_cost_saving))

    operating_profit = (
        total_revenue
        - fixed_total
        - acquisition_total
        - service_total
        + saving_total
    )

    # 初始投入依 dev_years 分年支出（開發期），之後為營運期
    dev_years = max(1, int(dev_years))
    development_outlay = np.where(
        project_years <= dev_years,
        initial_investment / dev_years,
        0.0
    )

    net_cash_flow = operating_profit - development_outlay
    cumulative_cash_flow = np.cumsum(net_cash_flow)

    discount_factor = (1 + discount_rate) ** project_years
    discounted_cumulative = np.cumsum(net_cash_flow / discount_factor)

    df = pd.DataFrame({
        "年度": project_years,
        "新進簽約戶數": new_customers,
        "新啟動客戶數": new_activated,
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
        "備用金池存款利差": spread_revenue,
        "豐存股手續費": dca_fee_revenue,
        "累積期資產通路收益": dca_aum_revenue,
        "包租代管轉介收入": referral_revenue,
        "金流劃撥手續費": transfer_revenue,
        "租金過水利差收入": float_revenue,
        "總收入": total_revenue,
        "年度固定成本": fixed_total,
        "獲客成本": acquisition_total,
        "客戶服務成本": service_total,
        "假設節省成本": saving_total,
        "年度營運損益": operating_profit,
        "開發期投入": development_outlay,
        "年度淨現金流": net_cash_flow,
        "累積現金流": cumulative_cash_flow,
        "折現後累積現金流": discounted_cumulative,
        "收入／平均 AUM（bps）": np.where(
            average_aum > 0,
            total_revenue / np.maximum(average_aum, 1e-9) * 10000,
            0.0
        ),
        "每戶平均年收入": np.where(
            average_customers > 0,
            total_revenue / np.maximum(average_customers, 1e-9),
            0.0
        )
    })

    break_even_rows = df[df["累積現金流"] >= 0]

    if len(break_even_rows) > 0:
        break_even_year = int(break_even_rows.iloc[0]["年度"])
        break_even_text = f"第 {break_even_year} 年"
    else:
        break_even_year = None
        break_even_text = f"超過 {years} 年"

    return df, break_even_year, break_even_text


def payback_text(df, column):
    """第一次由負轉正的年度；沒有則回傳「超過 N 年」。"""
    positive = df[df[column] >= 0]

    if len(positive) > 0:
        return f"第 {int(positive.iloc[0]['年度'])} 年"

    return f"超過 {len(df)} 年"


def bank_summary_row(df, break_even_text):
    """把一組財務結果整理成一列比較表。"""
    last = df.iloc[-1]
    n = len(df)
    positive = df[df["年度營運損益"] > 0]

    if len(positive) > 0:
        operating_text = f"第 {int(positive.iloc[0]['年度'])} 年"
    else:
        operating_text = f"超過 {n} 年"

    return {
        f"第 {n} 年有效客戶": int(round(last["年底有效客戶數"])),
        f"第 {n} 年底 AUM（億元）": last["年底 AUM"] / 100_000_000,
        f"{n} 年累積收入（萬元）": df["總收入"].sum() / 10_000,
        f"第 {n} 年累積現金流（萬元）": last["累積現金流"] / 10_000,
        "NPV（萬元）": last["折現後累積現金流"] / 10_000,
        "營運損益轉正": operating_text,
        "預估回本時間": break_even_text
    }


def solve_minimum(evaluate, low, high, iterations=22):
    """
    在 [low, high] 內找讓 evaluate(value) >= 0 的最小值（假設 evaluate 隨 value 遞增）。
    回傳 (狀態, 數值)：狀態為 "已達成"、"可達成" 或 "無法達成"。
    """
    if evaluate(low) >= 0:
        return "已達成", low

    if evaluate(high) < 0:
        return "無法達成", high

    for _ in range(iterations):
        mid = (low + high) / 2

        if evaluate(mid) >= 0:
            high = mid
        else:
            low = mid

    return "可達成", high


# ============================================================
# 側邊欄：Model A 參數（客戶端）
# ============================================================
st.sidebar.header("模型參數設定")

with st.sidebar.expander("客戶端①：時間與價格基準", expanded=True):

    price_basis = st.radio(
        "金額基準",
        [
            "入住時價格",
            "簽約時現價（含簽約至入住期間的成長）"
        ],
        index=0,
        help=(
            "入住時價格：租金、月費、生活費都視為 70 歲入住當下的金額。"
            "簽約時現價：這些金額是簽約當下的行情，"
            "到 70 歲前會依各自成長率成長（養生村費用通常漲得比租金快）。"
            "請依企劃書數字的實際定義選擇。"
        )
    )
    price_basis_current = price_basis.startswith("簽約時現價")

    sign_age = st.slider(
        "客戶簽約年齡（歲）",
        min_value=55,
        max_value=69,
        value=60,
        step=1
    )

    rent_monthly = st.number_input(
        "每月租金行情（元）",
        min_value=0,
        value=32000,
        step=1000
    )

    rent_growth = st.slider(
        "租金年成長率（%）",
        min_value=0.0,
        max_value=5.0,
        value=1.7,
        step=0.1
    ) / 100

    rent_aging_discount = st.slider(
        "老屋租金折減（%／年）",
        min_value=0.0,
        max_value=3.0,
        value=0.5,
        step=0.1,
        help="房屋逐年變舊，租金成長會被折減；此為示範假設。"
    ) / 100

    sc_monthly_fee = st.number_input(
        "養生村基本月費（元）",
        min_value=0,
        value=25000,
        step=1000
    )

    sc_growth = st.slider(
        "養生村月費年成長率（%）",
        min_value=0.0,
        max_value=6.0,
        value=3.0,
        step=0.1
    ) / 100

    inflation = st.slider(
        "一般生活費年成長率（%）",
        min_value=0.0,
        max_value=6.0,
        value=2.7,
        step=0.1
    ) / 100

    living_cost_monthly = st.number_input(
        "每月基本生活費（元）",
        min_value=0,
        value=15000,
        step=1000
    )

with st.sidebar.expander("客戶端②：入住時備用金（由累積期推算）", expanded=True):

    other_savings = st.number_input(
        "入住時其他存款（萬元）",
        min_value=0,
        value=160,
        step=10,
        help="客戶自己的現金或存款，不含房屋市值。"
    ) * 10000

    dca_monthly = st.number_input(
        "累積期每月定期定額（元／戶）",
        min_value=0,
        value=10000,
        step=1000,
        help="簽約後到 70 歲每月投入豐存股；Model B 的累積期 AUM 也使用這個數字。"
    )

    dca_return = st.slider(
        "累積期資產年化報酬率（%）",
        min_value=0.0,
        max_value=8.0,
        value=3.0,
        step=0.5
    ) / 100

    reserve_return = st.slider(
        "入住後備用金年報酬率（%）",
        min_value=0.0,
        max_value=4.0,
        value=0.0,
        step=0.5,
        help="預設 0%，代表不計入備用金的投資或利息收益（保守）。"
    ) / 100

with st.sidebar.expander("客戶端③：出租與房東成本", expanded=False):

    management_fee_rate = st.slider(
        "包租代管管理費率（%）",
        min_value=0.0,
        max_value=20.0,
        value=10.0,
        step=0.5
    ) / 100

    vacancy_months = st.slider(
        "一般出租每年空租月份",
        min_value=0,
        max_value=6,
        value=1,
        step=1
    )

    rent_drop_rate = st.slider(
        "一般出租租金下降幅度（%）",
        min_value=0,
        max_value=50,
        value=0,
        step=5
    ) / 100

    repair_monthly = st.number_input(
        "每月修繕預留金（元）",
        min_value=0,
        value=1500,
        step=500,
        help="企劃書第三重防護網提到修繕；示範假設，隨一般通膨成長。"
    )

    property_tax_monthly = st.number_input(
        "每月房屋稅與地價稅（元）",
        min_value=0,
        value=2000,
        step=500,
        help="出租期間的稅負，示範假設，請依實際稅單核實。"
    )

    rental_tax_rate = st.slider(
        "租金所得稅有效稅率（占租金收入 %）",
        min_value=0.0,
        max_value=15.0,
        value=3.0,
        step=0.5,
        help="示範假設。租賃所得通常可扣除設算的必要費用，實際稅率請依國稅局規定核實。"
    ) / 100

with st.sidebar.expander("客戶端④：醫療與失能", expanded=False):

    medical_monthly = st.number_input(
        "每月一般醫療自付支出（元）",
        min_value=0,
        value=2000,
        step=500
    )

    medical_growth = st.slider(
        "醫療費用年成長率（%）",
        min_value=0.0,
        max_value=8.0,
        value=3.5,
        step=0.1,
        help="通常高於一般通膨；示範假設。"
    ) / 100

    care_extra_monthly = st.number_input(
        "失能照護加價（元／月）",
        min_value=0,
        value=10000,
        step=1000,
        help="達到指定年齡後，在基本月費之外增加的照護費用；設 0 代表不計入。"
    )

    care_extra_start_age = st.slider(
        "失能照護加價開始年齡（歲）",
        min_value=70,
        max_value=95,
        value=85,
        step=1
    )

    care_growth = st.slider(
        "照護加價年成長率（%）",
        min_value=0.0,
        max_value=8.0,
        value=3.5,
        step=0.1
    ) / 100

    big_medical_cost = st.number_input(
        "一次性大額醫療事件（元，入住日幣值）",
        min_value=0,
        value=200000,
        step=50000,
        help="設 0 代表不計入。"
    )

    big_medical_age = st.slider(
        "大額醫療事件發生年齡（歲）",
        min_value=70,
        max_value=95,
        value=80,
        step=1
    )

with st.sidebar.expander("客戶端⑤：勞保年金", expanded=False):

    include_pension = st.checkbox(
        "納入勞保年金收入",
        value=True
    )

    pension_monthly = st.number_input(
        "每月勞保年金（元）",
        min_value=0,
        value=19200,
        step=1000,
        disabled=not include_pension
    )

    pension_start_age = st.number_input(
        "勞保年金開始領取年齡",
        min_value=70,
        max_value=95,
        value=70,
        step=1,
        help="模擬從 70 歲入住開始，因此下限為 70；70 歲前領取的年金不在模型範圍內。"
    )

with st.sidebar.expander("客戶端⑥：保證租金契約情境", expanded=False):

    guarantee_enabled = st.checkbox(
        "啟用保證租金契約情境",
        value=False
    )

    guarantee_ratio = st.slider(
        "保證租金為入住日市價的幾成（%）",
        min_value=60,
        max_value=100,
        value=85,
        step=1,
        disabled=not guarantee_enabled,
        help="保證租金通常低於市價；此為示範假設，實際比例依合作契約。"
    ) / 100

    guarantee_term_years = st.slider(
        "保證租金契約期限（年）",
        min_value=1,
        max_value=20,
        value=5,
        step=1,
        disabled=not guarantee_enabled
    )

    guarantee_default_months = st.slider(
        "業者中斷給付月數（0＝不模擬）",
        min_value=0,
        max_value=12,
        value=0,
        step=1,
        disabled=not guarantee_enabled
    )

    guarantee_default_year = st.slider(
        "中斷發生在契約第幾年",
        min_value=1,
        max_value=20,
        value=3,
        step=1,
        disabled=not guarantee_enabled
    )

    st.caption(
        "保證租金預設關閉，代表尚未假設已有正式契約。"
        "契約期間租金為名目固定值；期滿後回到一般出租。"
        "金額、期限、續約條件與違約責任應依合作契約確認。"
    )

with st.sidebar.expander("客戶端⑦：賣房入住對照組", expanded=False):

    house_value = st.number_input(
        "房屋目前市值（萬元）",
        min_value=0,
        value=1500,
        step=100,
        help="示範假設，請依實際房價核實。"
    ) * 10000

    house_growth = st.slider(
        "房價年成長率（%）",
        min_value=-3.0,
        max_value=5.0,
        value=1.0,
        step=0.5
    ) / 100

    sale_net_ratio = st.slider(
        "賣房淨得比例（扣除仲介、稅費後 %）",
        min_value=70,
        max_value=100,
        value=92,
        step=1
    ) / 100

# ============================================================
# 側邊欄：Model B 參數（銀行端）
# ============================================================
with st.sidebar.expander("銀行端①：專案預算與損益", expanded=False):

    projection_years = st.slider(
        "專案預測年數（年）",
        min_value=5,
        max_value=40,
        value=20,
        step=1,
        help="入住後的收入集中在後段，年數太短會低估長期收益。"
    )

    initial_investment = st.number_input(
        "初始專案投入（萬元）",
        min_value=0,
        value=1850,
        step=50
    ) * 10000

    dev_years = st.slider(
        "初始投入分攤年數（開發期）",
        min_value=1,
        max_value=3,
        value=2,
        step=1,
        help="1,850 萬元視為開發期的一次性投入，平均分攤在前幾年支出。"
    )

    discount_rate = st.slider(
        "折現率（%）",
        min_value=0.0,
        max_value=12.0,
        value=5.0,
        step=0.5,
        help="用於計算 NPV 與折現回收年；示範假設。"
    ) / 100

    fixed_cost_annual = st.number_input(
        "每年固定營運成本（萬元）",
        min_value=0,
        value=150,
        step=10
    ) * 10000

    service_cost_per_customer = st.number_input(
        "每戶年服務成本（元，啟動戶）",
        min_value=0,
        value=1500,
        step=500,
        help="客服、對帳、系統與合作夥伴分攤；示範假設。"
    )

    acquisition_cost = st.number_input(
        "每位新簽約戶獲客成本 CAC（元）",
        min_value=0,
        value=5000,
        step=1000
    )

    annual_cost_saving = st.number_input(
        "每年預估節省的營運成本（萬元）",
        min_value=0,
        value=0,
        step=10,
        help="須有自動化前後的作業成本資料才能估算，預設為 0。"
    ) * 10000

with st.sidebar.expander("銀行端②：收費與收入", expanded=False):

    trust_setup_fee = st.number_input(
        "每戶信託簽約費牌價（元）",
        min_value=0,
        value=5000,
        step=500
    )

    setup_fee_discount = st.slider(
        "簽約費優惠折扣（%）",
        min_value=0,
        max_value=100,
        value=0,
        step=10,
        help="企劃書若有開辦優惠，在此輸入折扣比例。"
    ) / 100

    trust_mgmt_fee_rate = st.slider(
        "信託年管理費率（%，計於備用金池）",
        min_value=0.1,
        max_value=2.0,
        value=0.3,
        step=0.1
    ) / 100

    pool_spread = st.slider(
        "備用金池存款利差（%／年）",
        min_value=0.0,
        max_value=2.0,
        value=0.0,
        step=0.1,
        help="信託專戶資金存放於銀行所產生的利差；沒有計算基礎前預設為 0。"
    ) / 100

    agent_referral_fee = st.number_input(
        "每戶包租代管轉介年收入（元，入住後）",
        min_value=0,
        value=2000,
        step=500
    )

    transfers_per_month = st.number_input(
        "每戶每月金流劃撥筆數（入住後）",
        min_value=0,
        value=2,
        step=1
    )

    transfer_fee = st.number_input(
        "每筆金流劃撥手續費（元）",
        min_value=0,
        value=0,
        step=5,
        help="企劃書若有收費標準再填入；預設為 0。"
    )

    dca_fee_rate = st.slider(
        "豐存股手續費率（占投入金額 %）",
        min_value=0.0,
        max_value=0.5,
        value=0.10,
        step=0.05
    ) / 100

    dca_aum_fee_rate = st.slider(
        "累積期資產通路收益率（%／年，占累積資產，預設 0）",
        min_value=0.0,
        max_value=1.5,
        value=0.0,
        step=0.1
    ) / 100

    include_float = st.checkbox(
        "納入租金過水短期停留資金（選用）",
        value=False
    )

    float_days = st.slider(
        "租金平均停留天數",
        min_value=1,
        max_value=30,
        value=15,
        step=1,
        disabled=not include_float
    )

    float_spread = st.slider(
        "停留資金存款利差（%）",
        min_value=0.0,
        max_value=2.0,
        value=0.5,
        step=0.1,
        disabled=not include_float
    ) / 100

with st.sidebar.expander("銀行端③：客群與獲客", expanded=False):

    sign_age_range = st.slider(
        "目標客群簽約年齡區間（歲）",
        min_value=55,
        max_value=70,
        value=(55, 65),
        step=1
    )
    sign_age_min, sign_age_max = sign_age_range

    activation_rate = st.slider(
        "簽約後實際啟動率（%）",
        min_value=10,
        max_value=100,
        value=70,
        step=5,
        help=(
            "零成本預開戶會有休眠戶：簽約不等於開始入金與定期定額。"
            "只有啟動戶才有 AUM 與收入，但獲客成本依簽約戶計算。示範假設。"
        )
    ) / 100

    custom_start_new = st.slider(
        "第 1 年新增簽約戶數（戶，自訂情境）",
        min_value=0,
        max_value=100,
        value=10,
        step=1
    )

    custom_annual_add = st.slider(
        "第 2 年起每年新增簽約戶數（戶，自訂情境）",
        min_value=0,
        max_value=200,
        value=30,
        step=5
    )

    custom_drop_rate = st.slider(
        "啟動戶每年流失率（%，自訂情境）",
        min_value=0.0,
        max_value=20.0,
        value=5.0,
        step=0.5
    ) / 100

st.sidebar.caption(
    "初始投入 1,850 萬元、租金 32,000 元及養生村月費 25,000 元來自企劃書。"
    "其餘參數多為示範假設，完整標示見「假設總表」分頁。"
)

# ============================================================
# 由側邊欄推導的共用設定
# ============================================================
years_to_move_in = MOVE_IN_AGE - sign_age
pre_years_a = years_to_move_in if price_basis_current else 0

dca_at_move_in = float(
    dca_balance(dca_monthly, dca_return, years_to_move_in)
)

# 入住時備用金 = 其他存款 + 累積期定期定額累積資產
current_reserve = other_savings + dca_at_move_in

# Model A 設定：Model A 與 Model B 共用（Model B 用它產生入住後備用金曲線）
a_base = dict(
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
    guarantee_ratio=guarantee_ratio,
    guarantee_term_years=guarantee_term_years,
    guarantee_default_start_month=(guarantee_default_year - 1) * 12,
    guarantee_default_months=guarantee_default_months,
    rent_aging_discount=rent_aging_discount,
    house_rented=True,
    repair_monthly=repair_monthly,
    property_tax_monthly=property_tax_monthly,
    rental_tax_rate=rental_tax_rate,
    medical_monthly=medical_monthly,
    medical_growth=medical_growth,
    care_extra_monthly=care_extra_monthly,
    care_extra_start_age=care_extra_start_age,
    care_growth=care_growth,
    big_medical_cost=big_medical_cost,
    big_medical_age=big_medical_age,
    reserve_return=reserve_return
)


def run_a(reserve=None, pre_years=None, **overrides):
    """以目前側邊欄設定執行 Model A；可覆寫部分參數。"""
    kwargs = resolve_a_kwargs(
        {**a_base, **overrides},
        pre_years_a if pre_years is None else pre_years
    )

    return simulate_retirement(
        current_reserve=current_reserve if reserve is None else reserve,
        **kwargs
    )


# Model B 共用設定（各情境與敏感度分析共用）
bank_kwargs = dict(
    initial_investment=initial_investment,
    dev_years=dev_years,
    discount_rate=discount_rate,
    trust_setup_fee=trust_setup_fee,
    setup_fee_discount=setup_fee_discount,
    trust_mgmt_fee_rate=trust_mgmt_fee_rate,
    pool_spread=pool_spread,
    agent_referral_fee=agent_referral_fee,
    transfers_per_month=transfers_per_month,
    transfer_fee=transfer_fee,
    fixed_cost_annual=fixed_cost_annual,
    service_cost_per_customer=service_cost_per_customer,
    annual_cost_saving=annual_cost_saving,
    acquisition_cost=acquisition_cost,
    activation_rate=activation_rate,
    sign_age_min=sign_age_min,
    sign_age_max=sign_age_max,
    dca_monthly=dca_monthly,
    dca_return=dca_return,
    dca_fee_rate=dca_fee_rate,
    dca_aum_fee_rate=dca_aum_fee_rate,
    other_savings=other_savings,
    include_float=include_float,
    float_days=float_days,
    float_spread=float_spread,
    a_base=a_base,
    price_basis_current=price_basis_current
)

# ============================================================
# 主畫面：兩個主要模型與假設總表
# ============================================================
tab_a, tab_b, tab_assump = st.tabs([
    "Model A｜客戶退休可行性",
    "Model B｜銀行商業可行性",
    "假設總表"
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
        "客戶在簽約後進入累積期（定期定額），70 歲入住養生村，"
        "房屋出租，模擬至 95 歲。"
        "入住時的備用金由「其他存款＋累積期資產」推算，不是手動輸入的固定數字。"
    )

    basis_text = (
        f"簽約時現價（簽約至入住 {years_to_move_in} 年間依各項成長率成長）"
        if price_basis_current else "入住時價格"
    )

    st.caption(
        f"金額基準：{basis_text}｜簽約年齡 {sign_age} 歲｜"
        f"入住時備用金 {current_reserve / 10000:,.0f} 萬元"
        f"（其他存款 {other_savings / 10000:,.0f} 萬元＋"
        f"累積期定期定額 {dca_at_move_in / 10000:,.0f} 萬元）"
    )

    result_a = run_a()

    if result_a["first_gap_age"] is None:
        gap_status = "未出現缺口"
        gap_age_text = "95 歲前無缺口"
    else:
        gap_status = "出現缺口"
        gap_age_text = f"{result_a['first_gap_age']:.1f} 歲"

    k1, k2, k3, k4 = st.columns(4)

    k1.metric("資金安全狀態", gap_status)
    k2.metric("首次缺口年齡", gap_age_text)
    k3.metric("累積未覆蓋缺口", money_wan(result_a["total_shortfall"]))
    k4.metric("95 歲備用金餘額", money_wan(result_a["ending_reserve"]))

    k5, k6, k7 = st.columns(3)

    k5.metric("入住時備用金", money_wan(current_reserve))
    k6.metric(
        "避免缺口所需入住備用金",
        money_wan(result_a["required_initial_reserve"])
    )
    k7.metric(
        "備用金差距（正＝尚缺）",
        money_wan(result_a["required_initial_reserve"] - current_reserve)
    )

    st.caption(
        "未覆蓋缺口指當月現金流超過當時可用備用金的金額；"
        "發生缺口時，模型不會自動假設外部資金補入。"
        "「避免缺口所需入住備用金」是整個期間累積現金流最低點的反推值，"
        "可直接對應信託專戶應該預先準備多少資金。"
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

    st.plotly_chart(fig_reserve, use_container_width=True)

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
            "房東成本（修繕與稅）": result_a["landlord_cost"][start:end].sum(),
            "養生村費用": result_a["sc_expense"][start:end].sum(),
            "基本生活費": result_a["living_expense"][start:end].sum(),
            "醫療與失能": result_a["health_expense"][start:end].sum(),
            "年度淨現金流": result_a["net_cash_flow"][start:end].sum()
        })

    df_retirement = pd.DataFrame(annual_rows)

    fig_flow = go.Figure()

    for column, sign in [
        ("租金收入", 1),
        ("勞保年金", 1),
        ("包租代管費", -1),
        ("房東成本（修繕與稅）", -1),
        ("養生村費用", -1),
        ("基本生活費", -1),
        ("醫療與失能", -1)
    ]:
        fig_flow.add_trace(
            go.Bar(
                x=df_retirement["年齡區間"],
                y=sign * df_retirement[column],
                name=column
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

    fig_flow.add_hline(y=0, line_dash="dash", line_color="gray")

    fig_flow.update_layout(
        title="退休收入與支出結構",
        xaxis_title="年齡區間",
        yaxis_title="金額（元／年）",
        barmode="relative",
        height=480
    )

    st.plotly_chart(fig_flow, use_container_width=True)

    with st.expander("查看退休現金流年度明細"):
        st.dataframe(
            df_retirement.style.format({
                column: "{:,.0f}"
                for column in df_retirement.columns
                if column != "年齡區間"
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
    scenario_curves = []

    for scenario in scenario_definitions:
        r = run_a(
            include_pension=scenario["pension"],
            rent_drop_rate=scenario["rent_drop"],
            guarantee_enabled=scenario["guarantee"]
        )

        scenario_curves.append((scenario["情境"], r))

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

    for name, r in scenario_curves:
        fig_scenarios.add_trace(
            go.Scatter(
                x=r["age_axis"],
                y=r["reserve_fund"],
                mode="lines",
                name=name
            )
        )

    fig_scenarios.update_layout(
        title="不同退休防護情境下的備用金變化",
        xaxis_title="年齡（歲）",
        yaxis_title="備用金餘額（元）",
        height=450
    )

    st.plotly_chart(fig_scenarios, use_container_width=True)

    st.info(
        "保證租金情境是契約假設模擬，不代表合作業者已承諾提供該金額。"
        "保證租金以入住日市價打折後固定給付，契約期限屆滿後回到一般出租假設；"
        "可在左側模擬業者中斷給付的違約情境。"
    )

    st.divider()

    # --------------------------------------------------------
    # 區塊 2-1：租金 × 養生村月費壓力矩陣
    # --------------------------------------------------------
    st.subheader("區塊 2-1｜租金 × 養生村月費壓力矩陣")

    st.write(
        "同時改變租金與養生村月費，檢視在目前其他設定下，"
        "哪些組合會出現缺口。中間格為目前設定。"
    )

    rent_multipliers = [0.7, 0.85, 1.0, 1.15, 1.3]
    fee_multipliers = [0.8, 0.9, 1.0, 1.1, 1.2]

    grid_rents = [round(rent_monthly * m, -2) for m in rent_multipliers]
    grid_fees = [round(sc_monthly_fee * m, -2) for m in fee_multipliers]

    gap_z, gap_text, req_z, req_text = [], [], [], []

    for fee_value in grid_fees:
        gap_row, gap_text_row, req_row, req_text_row = [], [], [], []

        for rent_value in grid_rents:
            r = run_a(
                rent_monthly=rent_value,
                sc_monthly_fee=fee_value
            )

            if r["first_gap_age"] is None:
                gap_row.append(96.0)
                gap_text_row.append("無缺口")
            else:
                gap_row.append(r["first_gap_age"])
                gap_text_row.append(f"{r['first_gap_age']:.1f} 歲")

            required_wan = r["required_initial_reserve"] / 10000
            req_row.append(required_wan)
            req_text_row.append(f"{required_wan:,.0f}")

        gap_z.append(gap_row)
        gap_text.append(gap_text_row)
        req_z.append(req_row)
        req_text.append(req_text_row)

    x_labels = [f"{v:,.0f}" for v in grid_rents]
    y_labels = [f"{v:,.0f}" for v in grid_fees]

    heat_left, heat_right = st.columns(2)

    fig_heat_gap = go.Figure(
        data=go.Heatmap(
            z=gap_z,
            x=x_labels,
            y=y_labels,
            text=gap_text,
            texttemplate="%{text}",
            colorscale="RdYlGn",
            showscale=False
        )
    )

    fig_heat_gap.update_layout(
        title="首次缺口年齡（綠＝95 歲前無缺口）",
        xaxis_title="每月租金（元）",
        yaxis_title="養生村月費（元）",
        height=420
    )

    fig_heat_req = go.Figure(
        data=go.Heatmap(
            z=req_z,
            x=x_labels,
            y=y_labels,
            text=req_text,
            texttemplate="%{text}",
            colorscale="RdYlGn_r",
            showscale=False
        )
    )

    fig_heat_req.update_layout(
        title="避免缺口所需入住備用金（萬元）",
        xaxis_title="每月租金（元）",
        yaxis_title="養生村月費（元）",
        height=420
    )

    heat_left.plotly_chart(fig_heat_gap, use_container_width=True)
    heat_right.plotly_chart(fig_heat_req, use_container_width=True)

    st.divider()

    # --------------------------------------------------------
    # 區塊 2-2：賣房入住 vs 出租房屋
    # --------------------------------------------------------
    st.subheader("區塊 2-2｜賣房入住 vs 出租房屋")

    st.write(
        "對照兩種作法：在入住時賣掉房屋，把淨得金額放進備用金；"
        "或保留房屋出租，用租金支應養生村費用。"
    )

    house_at_move_in = house_value * ((1 + house_growth) ** years_to_move_in)
    sale_proceeds = house_at_move_in * sale_net_ratio

    house_at_end = house_value * (
        (1 + house_growth) ** (MODEL_END_AGE - sign_age)
    )

    r_rent = result_a
    r_sell = run_a(
        reserve=current_reserve + sale_proceeds,
        house_rented=False
    )

    def gap_text_of(r):
        if r["first_gap_age"] is None:
            return "未出現"
        return f"{r['first_gap_age']:.1f} 歲"

    df_house = pd.DataFrame([
        {
            "方案": "出租房屋（本專案）",
            "入住時備用金（元）": current_reserve,
            "首次缺口年齡": gap_text_of(r_rent),
            "95 歲備用金（元）": r_rent["ending_reserve"],
            "95 歲房屋價值（元）": house_at_end,
            "95 歲合計資產（元）": r_rent["ending_reserve"] + house_at_end
        },
        {
            "方案": "賣房入住",
            "入住時備用金（元）": current_reserve + sale_proceeds,
            "首次缺口年齡": gap_text_of(r_sell),
            "95 歲備用金（元）": r_sell["ending_reserve"],
            "95 歲房屋價值（元）": 0.0,
            "95 歲合計資產（元）": r_sell["ending_reserve"]
        }
    ])

    st.dataframe(
        df_house.style.format({
            "入住時備用金（元）": "{:,.0f}",
            "95 歲備用金（元）": "{:,.0f}",
            "95 歲房屋價值（元）": "{:,.0f}",
            "95 歲合計資產（元）": "{:,.0f}"
        }),
        use_container_width=True
    )

    st.caption(
        f"入住時房價 {house_at_move_in / 10000:,.0f} 萬元，"
        f"賣房淨得 {sale_proceeds / 10000:,.0f} 萬元（淨得比例 {sale_net_ratio * 100:.0f}%）。"
        "房屋價值與賣房淨得比例是示範假設，且未計入土地增值稅、房地合一稅等個案稅負；"
        "賣房後的資金僅放在備用金，不計投資報酬（除非調整「入住後備用金年報酬率」）。"
        "兩方案的差異主要在於：出租方案保留房屋資產與傳承，但現金流依賴租金與房況；"
        "賣房方案現金較充裕，但失去房屋。逆向抵押等方案尚未納入，因為需要銀行商品條件才能建模。"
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

            **模型結構**
            - 入住時備用金 = 其他存款 + 簽約後到 70 歲的定期定額累積資產（不再是手動輸入的固定數字）。
            - 價格基準可切換：「入住時價格」代表輸入金額是 70 歲當下的行情；
              「簽約時現價」代表是簽約當下的行情，到入住前會依各自成長率成長（養生村月費通常漲得比租金快，所以此基準較保守）。
            - 租金：成長率與屋齡折減（老屋租金成長被折減）、空租、租金下降情境、包租代管費。
            - 房東成本：修繕預留、房屋稅與地價稅、租金所得稅。
            - 醫療與失能：一般醫療（成長率可高於通膨）、失能照護加價、一次性大額醫療事件。
            - 保證租金：以入住日市價打折、契約期間名目固定，可模擬業者中斷給付。

            **尚待驗證的模型假設（皆為示範值）**
            - 租金成長率、養生村費用成長率、生活費通膨率，需以內政部租金資料與主計總處 CPI 核實。
            - 屋齡折減、修繕、房屋稅、租金所得稅有效稅率、醫療與失能參數。
            - 勞保年金：企劃尚未提供個案核定金額，19,200 元僅為可調整的示範假設。
            - 其他存款、累積期月投入與報酬率、房屋市值與賣房淨得比例。
            - 保證租金契約金額、期限、調升條款、違約條件。

            **重要限制**
            - 此模型是情境推估，不是正式財務規劃或保證收益。
            - 保證租金的實際法律效果取決於契約條款與業者履約能力。
            - 養生村費用是否含押金、入住金、保險與其他費用，仍須另行確認。
            """
        )


# ============================================================
# Model B：區塊 3、4
# ============================================================
with tab_b:

    st.header("區塊 3｜銀行獲利與信託資產管理規模")

    st.write(
        "客戶依簽約年度與簽約年齡分群（cohort）。簽約後只有「啟動戶」才有資產與收入；"
        "累積期（簽約後至 70 歲）計入豐存股定期定額資產，"
        "70 歲入住後改計信託專戶備用金池（直接引用 Model A 的備用金曲線），"
        "並可選擇納入租金過水的短期停留資金。"
    )

    st.info(
        "本頁與 Model A 共用同一組客戶軌跡：Model A 的租金、養生村月費、醫療、房東成本、"
        "價格基準與累積期定期定額，都會連動改變備用金池，進而改變銀行收入。"
        "選「自訂情境」時，客戶成長隨左側「銀行端③」滑桿即時變動。"
    )

    acquisition_scenario = st.radio(
        "選擇主要財務預測情境",
        ["保守情境", "基準情境", "樂觀情境", "自訂情境"],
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
    total_revenue_all = float(df_bank["總收入"].sum())
    final_npv = float(last_year["折現後累積現金流"])

    operating_break_even_text = payback_text(df_bank, "年度營運損益")
    discounted_payback_text = payback_text(df_bank, "折現後累積現金流")

    if last_year["年底有效客戶數"] > 0:
        retired_share = (
            last_year["年底已入住客戶"] / last_year["年底有效客戶數"]
        )
    else:
        retired_share = 0.0

    st.caption(
        f"目前套用：{acquisition_scenario}｜第 1 年簽約 {start_new:g} 戶、"
        f"之後每年簽約 {annual_add:g} 戶、啟動率 {activation_rate * 100:.0f}%、"
        f"啟動戶年流失率 {drop_rate * 100:.1f}%｜"
        f"客群簽約年齡 {sign_age_min}–{sign_age_max} 歲｜"
        f"累積期每月投入 {dca_monthly:,.0f} 元｜"
        f"預測 {years} 年"
    )

    row1_left, row1_right = st.columns(2)
    row2_left, row2_right = st.columns(2)
    row3_left, row3_right = st.columns(2)
    row4_left, row4_right = st.columns(2)

    row1_left.metric(f"第 {years} 年有效（啟動）客戶", f"{final_customers:,} 戶")
    row1_right.metric(f"第 {years} 年底 AUM", money_auto(final_aum))

    row2_left.metric(f"{years} 年累積收入", money_auto(total_revenue_all))
    row2_right.metric(f"{years} 年 NPV（折現率 {discount_rate * 100:.1f}%）", money_auto(final_npv))

    row3_left.metric("年度營運損益轉正", operating_break_even_text)
    row3_right.metric("累積現金流回收初始投入", break_even_text)

    row4_left.metric(
        f"第 {years} 年收入／平均 AUM",
        f"{last_year['收入／平均 AUM（bps）']:,.1f} bps"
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
        "「年度營運損益轉正」指單一年度收入大於當年營運成本；"
        "「累積現金流回收初始投入」指扣除初始投入後的累積現金流轉正；"
        f"「折現後回收」為 {discounted_payback_text}。三者不是同一件事。"
    )

    if (
        total_revenue_all > 0
        and df_bank["信託管理費"].sum() / total_revenue_all < 0.2
        and last_year["年底已入住客戶"] < 1
    ):
        st.warning(
            "目前預測年數內幾乎沒有客戶進入入住後階段，銀行收入主要來自累積期收入。"
            "可拉長預測年數，或把簽約年齡區間調高。"
        )

    # AUM 組成（堆疊）
    fig_aum = go.Figure()

    for column, label in [
        ("豐存股累積資產", "豐存股累積資產（累積期）"),
        ("信託備用金池", "信託備用金池（入住後，引用 Model A）"),
        ("租金過水資金", "租金過水資金（選用）")
    ]:
        fig_aum.add_trace(
            go.Bar(x=df_bank["年度"], y=df_bank[column], name=label)
        )

    fig_aum.update_layout(
        title="年底 AUM 組成與成長預測",
        xaxis_title="專案年度",
        yaxis_title="AUM（元）",
        barmode="stack",
        height=420
    )

    st.plotly_chart(fig_aum, use_container_width=True)

    # 客戶階段結構（堆疊面積）
    fig_phase = go.Figure()

    fig_phase.add_trace(
        go.Scatter(
            x=df_bank["年度"],
            y=df_bank["年底累積期客戶"],
            mode="lines",
            stackgroup="one",
            name="累積期客戶（尚未入住）"
        )
    )

    fig_phase.add_trace(
        go.Scatter(
            x=df_bank["年度"],
            y=df_bank["年底已入住客戶"],
            mode="lines",
            stackgroup="one",
            name="已入住客戶（備用金池 + 包租轉介）"
        )
    )

    fig_phase.update_layout(
        title="年底啟動客戶所處階段",
        xaxis_title="專案年度",
        yaxis_title="客戶數（戶）",
        height=380
    )

    st.plotly_chart(fig_phase, use_container_width=True)

    # 單戶 AUM 生命週期
    example_sign_age = int(round((sign_age_min + sign_age_max) / 2))

    example_curve = build_reserve_curves(
        [example_sign_age], dca_monthly, dca_return, other_savings,
        a_base, price_basis_current
    )[example_sign_age]

    life_ages = np.arange(
        example_sign_age, MODEL_END_AGE + 1e-9, 1 / 12
    )

    life_dca, life_pool, life_float = customer_lifecycle(
        life_ages,
        life_ages - example_sign_age,
        example_curve,
        dca_monthly,
        dca_return,
        include_float,
        float_days
    )

    fig_life = go.Figure()

    for series, label in [
        (life_dca, "豐存股累積資產"),
        (life_pool, "信託備用金池（Model A）"),
        (life_float, "租金過水資金")
    ]:
        fig_life.add_trace(
            go.Scatter(
                x=life_ages,
                y=series,
                mode="lines",
                name=label,
                stackgroup="one"
            )
        )

    fig_life.add_vline(
        x=MOVE_IN_AGE,
        line_dash="dash",
        annotation_text="70 歲入住：資產轉入信託專戶"
    )

    fig_life.update_layout(
        title=f"單一啟動客戶的 AUM 生命週期（{example_sign_age} 歲簽約為例）",
        xaxis_title="年齡（歲）",
        yaxis_title="該客戶 AUM（元）",
        height=420
    )

    st.plotly_chart(fig_life, use_container_width=True)

    st.caption(
        "入住時，累積期資產與客戶其他存款一起轉入信託專戶。"
        "70 歲後的曲線與 Model A 的備用金餘額一致；備用金耗盡後，該客戶的備用金池 AUM 歸零，"
        "銀行的管理費收入也隨之消失。這是銀行端必須檢視的風險：客戶越長壽、備用金越薄，銀行後段收入越少。"
    )

    # 收入來源拆解
    fig_revenue = go.Figure()

    revenue_columns = [
        "信託簽約費",
        "信託管理費",
        "備用金池存款利差",
        "豐存股手續費",
        "累積期資產通路收益",
        "包租代管轉介收入",
        "金流劃撥手續費",
        "租金過水利差收入"
    ]

    for column in revenue_columns:
        fig_revenue.add_trace(
            go.Bar(x=df_bank["年度"], y=df_bank[column], name=column)
        )

    fig_revenue.update_layout(
        title="銀行年度收入來源拆解",
        xaxis_title="專案年度",
        yaxis_title="收入（元）",
        barmode="stack",
        height=420
    )

    st.plotly_chart(fig_revenue, use_container_width=True)

    # 年度損益與累積現金流
    fig_profit = go.Figure()

    fig_profit.add_trace(
        go.Bar(
            x=df_bank["年度"],
            y=df_bank["年度營運損益"],
            name="年度營運損益（不含初始投入）"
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

    fig_profit.add_trace(
        go.Scatter(
            x=df_bank["年度"],
            y=df_bank["折現後累積現金流"],
            mode="lines",
            name="折現後累積現金流（NPV 走勢）",
            line=dict(width=2, dash="dot")
        )
    )

    fig_profit.add_hline(y=0, line_dash="dash", line_color="gray")

    fig_profit.update_layout(
        title="銀行年度損益與投資回收",
        xaxis_title="專案年度",
        yaxis_title="金額（元）",
        height=450
    )

    st.plotly_chart(fig_profit, use_container_width=True)

    st.subheader(f"銀行端 {years} 年財務預測")

    with st.expander("查看完整財務表格", expanded=False):
        money_columns = [
            "年底 AUM", "豐存股累積資產", "信託備用金池", "租金過水資金",
            "平均 AUM", "信託簽約費", "信託管理費", "備用金池存款利差",
            "豐存股手續費", "累積期資產通路收益", "包租代管轉介收入",
            "金流劃撥手續費", "租金過水利差收入", "總收入", "年度固定成本",
            "獲客成本", "客戶服務成本", "假設節省成本", "年度營運損益",
            "開發期投入", "年度淨現金流", "累積現金流", "折現後累積現金流",
            "每戶平均年收入"
        ]
        count_columns = [
            "新進簽約戶數", "新啟動客戶數", "流失客戶數", "年底有效客戶數",
            "平均有效客戶數", "年底累積期客戶", "年底已入住客戶"
        ]

        table_format = {c: "{:,.0f}" for c in money_columns}
        table_format.update({c: "{:,.1f}" for c in count_columns})
        table_format["收入／平均 AUM（bps）"] = "{:,.1f}"

        st.dataframe(
            df_bank.style.format(table_format),
            use_container_width=True
        )

    st.divider()

    # --------------------------------------------------------
    # 區塊 4：情境與敏感度分析
    # --------------------------------------------------------
    st.header("區塊 4｜獲客情境與財務敏感度分析")

    st.write(
        "比較不同獲客成長速度下的客戶規模、AUM、"
        "累積現金流與 NPV，並檢視銀行最在意的收益驅動因子。"
    )

    sensitivity_format = {
        f"第 {years} 年底 AUM（億元）": "{:,.2f}",
        f"{years} 年累積收入（萬元）": "{:,.0f}",
        f"第 {years} 年累積現金流（萬元）": "{:,.0f}",
        "NPV（萬元）": "{:,.0f}"
    }

    bank_scenarios = [
        {"名稱": "保守情境", "start_new": 5, "annual_add": 10, "drop_rate": 0.10},
        {"名稱": "基準情境", "start_new": 10, "annual_add": 30, "drop_rate": 0.05},
        {"名稱": "樂觀情境", "start_new": 20, "annual_add": 60, "drop_rate": 0.03},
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

    fig_sensitivity.add_hline(y=0, line_dash="dash", line_color="gray")

    fig_sensitivity.update_layout(
        title="不同獲客情境下的累積現金流比較",
        xaxis_title="專案年度",
        yaxis_title="累積現金流（元）",
        height=450
    )

    st.plotly_chart(fig_sensitivity, use_container_width=True)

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

    def show_sensitivity(title, label_name, options, make_override):
        st.subheader(title)

        table = pd.DataFrame([
            run_variant(label_name, text, **make_override(value))
            for text, value in options
        ])

        st.dataframe(
            table.style.format(sensitivity_format),
            use_container_width=True
        )

    show_sensitivity(
        "信託管理費率敏感度分析",
        "信託年管理費率",
        [(f"{p:.1f}%", p) for p in [0.2, 0.3, 0.5, 0.7, 1.0]],
        lambda p: dict(trust_mgmt_fee_rate=p / 100)
    )

    show_sensitivity(
        "簽約後啟動率敏感度分析",
        "簽約後啟動率",
        [(f"{p}%", p) for p in [30, 50, 70, 90, 100]],
        lambda p: dict(activation_rate=p / 100)
    )

    show_sensitivity(
        "備用金池存款利差敏感度分析",
        "備用金池存款利差",
        [(f"{p:.1f}%", p) for p in [0.0, 0.2, 0.5, 1.0]],
        lambda p: dict(pool_spread=p / 100)
    )

    show_sensitivity(
        "入住時其他存款敏感度分析",
        "入住時其他存款",
        [(f"{p:,} 萬元", p) for p in [50, 100, 160, 300, 500]],
        lambda p: dict(other_savings=p * 10000)
    )

    show_sensitivity(
        "目標客群簽約年齡敏感度分析",
        "簽約年齡區間",
        [
            (f"{lo}–{hi} 歲", (lo, hi))
            for lo, hi in [(55, 65), (58, 65), (60, 65), (62, 67), (65, 70)]
        ],
        lambda p: dict(sign_age_min=p[0], sign_age_max=p[1])
    )

    show_sensitivity(
        "累積期每月定期定額投入敏感度分析",
        "每月定期定額（元／戶）",
        [(f"{p:,}", p) for p in [0, 5000, 10000, 20000, 30000]],
        lambda p: dict(dca_monthly=p)
    )

    st.caption(
        "以上敏感度分析皆以目前選定的獲客情境為基礎，"
        "每次只改變表中標示的那一個參數，其餘維持左側目前設定。"
    )

    # --------------------------------------------------------
    # 反推：要達成目標，需要什麼條件
    # --------------------------------------------------------
    st.subheader("反推：要達成目標需要什麼條件")

    st.write(
        "把問題反過來：在其他條件不變時，單一參數至少要多少，"
        f"才能讓 {years} 年的累積現金流（或 NPV）轉正。"
    )

    run_reverse = st.checkbox("計算反推表（約需數秒）", value=False)

    if run_reverse:
        target_metric = st.radio(
            "回收標準",
            ["累積現金流轉正", "NPV 轉正"],
            index=0,
            horizontal=True
        )

        def final_value(override, scale_signups=1.0):
            m, _, _ = build_bank_model(
                start_new=start_new * scale_signups,
                annual_add=annual_add * scale_signups,
                drop_rate=drop_rate,
                years=years,
                **{**bank_kwargs, **override}
            )

            if target_metric == "NPV 轉正":
                return float(m.iloc[-1]["折現後累積現金流"])

            return float(m.iloc[-1]["累積現金流"])

        reverse_rows = []

        status, value = solve_minimum(
            lambda x: final_value({}, scale_signups=x), 0.1, 200.0
        )
        reverse_rows.append({
            "參數": "簽約規模（目前情境的幾倍）",
            "結果": status,
            "所需數值": f"{value:.2f} 倍"
            + (
                f"（約每年 {annual_add * value:,.0f} 戶）"
                if annual_add > 0 else ""
            )
        })

        for label, key, low, high, to_text in [
            ("信託年管理費率", "trust_mgmt_fee_rate", 0.001, 0.05,
             lambda v: f"{v * 100:.2f}%"),
            ("簽約後啟動率", "activation_rate", 0.1, 1.0,
             lambda v: f"{v * 100:.0f}%"),
            ("每戶信託簽約費牌價", "trust_setup_fee", 0.0, 100000.0,
             lambda v: f"{v:,.0f} 元"),
            ("備用金池存款利差", "pool_spread", 0.0, 0.03,
             lambda v: f"{v * 100:.2f}%")
        ]:
            status, value = solve_minimum(
                lambda x, key=key: final_value({key: x}), low, high
            )

            reverse_rows.append({
                "參數": label,
                "結果": status,
                "所需數值": (
                    "—" if status == "無法達成" else to_text(value)
                )
            })

        st.dataframe(pd.DataFrame(reverse_rows), use_container_width=True)

        st.caption(
            "「無法達成」代表即使調到搜尋範圍上限，仍不足以達標，通常表示"
            "單靠該參數不夠，需要結構性調整（例如客群年齡、獲客成本或初始投入）。"
            "搜尋上限：管理費率 5%、啟動率 100%、簽約費 10 萬元、存款利差 3%、簽約規模 200 倍；"
            "出現過高的數值本身就是警訊，不代表可行。"
        )

    # ========================================================
    # Model B 資料說明
    # ========================================================
    with st.expander("Model B：資料來源與假設說明"):
        st.markdown(
            """
            **企劃書已提供的資料**
            - 初始專案預算：1,850 萬元（模型視為開發期投入，依設定分攤在前 1–3 年）。
            - 預計收入類型：信託簽約費、信託管理費、包租代管轉介收入。
            - 預期效益方向：長期 AUM 沉澱、持續性管理費收入及數位流程降低成本。
            - 目標客群：55–65 歲有房的預備退休族。

            **客戶與 AUM 的由下而上定義**
            - 客戶依簽約年度與簽約年齡分群；簽約年齡在設定區間內平均分佈，假設每年年中簽約。
            - 簽約不等於啟動：只有啟動戶（簽約數 × 啟動率）才有資產與收入，但獲客成本依簽約戶計算。
            - 累積期（簽約後至 70 歲）：豐存股定期定額累積資產。
            - 入住後（70–95 歲）：信託專戶備用金池，直接引用 Model A 的備用金曲線；
              入住時專戶起始金額 = 其他存款 + 累積期資產。
            - 租金過水資金（選用）：租金流入信託專戶到支付養生村費用之間的平均停留資金。
            - 客戶流失時，其資產一併離開。備用金耗盡後，該客戶備用金池 AUM 歸零。
            - 以上 AUM 是模型推估，不是已取得的客戶資產，也不是房屋市值。

            **收入與成本**
            - 收入：信託簽約費（可設優惠折扣）、信託管理費（計於備用金池）、備用金池存款利差、
              豐存股手續費、累積期資產通路收益、包租代管轉介收入（入住後）、
              金流劃撥手續費、租金過水利差。
            - 成本：每年固定營運成本、每位新簽約戶 CAC、每戶年服務成本、開發期投入。
            - 「年度營運損益轉正」、「累積現金流回收」與「NPV」是三個不同指標。

            **目前尚未取得正式數據的假設**
            - 每年新增簽約戶數、啟動率、流失率、獲客成本、每戶服務成本。
            - 每月定期定額金額、累積期報酬率、其他存款。
            - 簽約費、管理費率、手續費率、轉介收入、存款利差、劃撥手續費、折現率、固定成本。

            **刻意未納入**
            - 「每年節省成本」預設為零：需有自動化前後的單據件數、單件人工成本與自動化率，
              並以人工抽樣驗證，才能用公式估算。
            - 稅負、資本成本以外的風險調整、通膨對固定成本的影響。
            - 回本與 NPV 是依模型假設推估，不是獲利保證。
            """
        )


# ============================================================
# 假設總表：每個參數的來源標示
# ============================================================
with tab_assump:

    st.header("假設總表｜每個數字從哪裡來")

    st.write(
        "評審最常問的是「這個數字哪來的」。下表列出模型使用的所有主要參數與目前值，"
        "並標示來源類別。**示範假設**代表尚無資料支持，只是讓模型能運作的暫定值，"
        "結論須視為「在這些假設下」成立。"
    )

    PLAN = "企劃書給定"
    PUBLIC = "公開資料（待核實）"
    DEMO = "示範假設"

    assumption_rows = [
        # ---- Model A ----
        ("A", "每月租金", f"{rent_monthly:,.0f} 元", PLAN, "企劃書基準"),
        ("A", "養生村基本月費", f"{sc_monthly_fee:,.0f} 元", PLAN, "企劃書基準"),
        ("A", "模擬年齡", "70 → 95 歲", PLAN, "企劃書設定"),
        ("A", "金額基準", price_basis, DEMO, "企劃書數字的定義需確認；兩種基準結果差異大"),
        ("A", "租金年成長率", f"{rent_growth * 100:.1f}%", PUBLIC, "原設定；應以內政部租金指標核實"),
        ("A", "一般生活費成長率", f"{inflation * 100:.1f}%", PUBLIC, "原設定；應以主計總處 CPI 核實"),
        ("A", "養生村月費成長率", f"{sc_growth * 100:.1f}%", DEMO, "尚無業者調價資料"),
        ("A", "老屋租金折減", f"{rent_aging_discount * 100:.1f}%／年", DEMO, "尚無屋齡租金資料"),
        ("A", "每月基本生活費", f"{living_cost_monthly:,.0f} 元", DEMO, "可參考主計總處家庭收支調查"),
        ("A", "勞保年金", f"{pension_monthly:,.0f} 元／月" if include_pension else "不計入", DEMO, "依勞保局公式個案試算"),
        ("A", "勞保年金起領年齡", f"{pension_start_age} 歲", PUBLIC, "依勞保法規"),
        ("A", "其他存款", f"{other_savings / 10000:,.0f} 萬元", DEMO, "客群資產分布未取得"),
        ("A", "累積期每月定期定額", f"{dca_monthly:,.0f} 元", DEMO, "需豐存股客戶資料"),
        ("A", "累積期報酬率", f"{dca_return * 100:.1f}%", DEMO, "非保證報酬"),
        ("A", "入住後備用金報酬率", f"{reserve_return * 100:.1f}%", DEMO, "預設 0%（保守）"),
        ("A", "包租代管管理費率", f"{management_fee_rate * 100:.1f}%", DEMO, "待合作業者報價"),
        ("A", "每年空租月份", f"{vacancy_months} 個月", DEMO, "待租賃市場資料"),
        ("A", "修繕預留", f"{repair_monthly:,.0f} 元／月", DEMO, "待依屋況估算"),
        ("A", "房屋稅與地價稅", f"{property_tax_monthly:,.0f} 元／月", DEMO, "待依實際稅單"),
        ("A", "租金所得稅有效稅率", f"{rental_tax_rate * 100:.1f}%", DEMO, "待依國稅局規定核實"),
        ("A", "一般醫療自付", f"{medical_monthly:,.0f} 元／月", DEMO, "待健保統計核實"),
        ("A", "醫療費用成長率", f"{medical_growth * 100:.1f}%", DEMO, "高於一般通膨的假設"),
        ("A", "失能照護加價", f"{care_extra_monthly:,.0f} 元／月，{care_extra_start_age} 歲起", DEMO, "待養生村照護費率"),
        ("A", "一次性大額醫療", f"{big_medical_cost:,.0f} 元，{big_medical_age} 歲", DEMO, "情境設定"),
        ("A", "保證租金", (f"市價 {guarantee_ratio * 100:.0f}%，{guarantee_term_years} 年" if guarantee_enabled else "未啟用"), DEMO, "待合作契約"),
        ("A", "房屋市值", f"{house_value / 10000:,.0f} 萬元", DEMO, "僅用於賣房對照"),
        ("A", "房價成長率", f"{house_growth * 100:.1f}%", DEMO, "僅用於賣房對照"),
        ("A", "賣房淨得比例", f"{sale_net_ratio * 100:.0f}%", DEMO, "未含個案稅負"),
        # ---- Model B ----
        ("B", "初始專案投入", f"{initial_investment / 10000:,.0f} 萬元", PLAN, "企劃書預算"),
        ("B", "目標客群簽約年齡", f"{sign_age_min}–{sign_age_max} 歲", PLAN, "企劃書：55–65 歲有房預備退休族"),
        ("B", "開發期分攤年數", f"{dev_years} 年", DEMO, "預算支出時程未提供"),
        ("B", "折現率", f"{discount_rate * 100:.1f}%", DEMO, "應採銀行內部資金成本"),
        ("B", "簽約後啟動率", f"{activation_rate * 100:.0f}%", DEMO, "零成本預開戶的休眠比例未知"),
        ("B", "每年新增簽約戶數", f"第 1 年 {start_new:g}、之後 {annual_add:g}", DEMO, "待通路與試辦資料"),
        ("B", "啟動戶年流失率", f"{drop_rate * 100:.1f}%", DEMO, "待試辦資料"),
        ("B", "信託簽約費牌價", f"{trust_setup_fee:,.0f} 元（優惠 {setup_fee_discount * 100:.0f}%）", DEMO, "企劃列為收入類型，金額未提供"),
        ("B", "信託年管理費率", f"{trust_mgmt_fee_rate * 100:.2f}%", DEMO, "待信託商品條件"),
        ("B", "備用金池存款利差", f"{pool_spread * 100:.2f}%", DEMO, "預設 0，需資金成本資料"),
        ("B", "包租代管轉介年收入", f"{agent_referral_fee:,.0f} 元／戶", DEMO, "企劃列為收入類型，金額未提供"),
        ("B", "金流劃撥手續費", f"{transfers_per_month} 筆／月 × {transfer_fee:,.0f} 元", DEMO, "預設費用 0"),
        ("B", "豐存股手續費率", f"{dca_fee_rate * 100:.2f}%", DEMO, "待商品條件"),
        ("B", "累積期資產通路收益率", f"{dca_aum_fee_rate * 100:.2f}%", DEMO, "預設 0"),
        ("B", "每年固定營運成本", f"{fixed_cost_annual / 10000:,.0f} 萬元", DEMO, "待內部成本估算"),
        ("B", "每戶年服務成本", f"{service_cost_per_customer:,.0f} 元", DEMO, "待內部成本估算"),
        ("B", "獲客成本 CAC", f"{acquisition_cost:,.0f} 元／簽約戶", DEMO, "待通路成本估算"),
        ("B", "每年節省成本", f"{annual_cost_saving / 10000:,.0f} 萬元", DEMO, "預設 0；需自動化前後作業資料"),
    ]

    df_assumptions = pd.DataFrame(
        assumption_rows,
        columns=["模型", "參數", "目前值", "來源標示", "備註"]
    )

    source_filter = st.radio(
        "篩選來源",
        ["全部", PLAN, PUBLIC, DEMO],
        index=0,
        horizontal=True
    )

    if source_filter != "全部":
        df_shown = df_assumptions[df_assumptions["來源標示"] == source_filter]
    else:
        df_shown = df_assumptions

    st.dataframe(df_shown, use_container_width=True, hide_index=True)

    counts = df_assumptions["來源標示"].value_counts()

    st.caption(
        f"共 {len(df_assumptions)} 項：企劃書給定 {int(counts.get(PLAN, 0))} 項、"
        f"公開資料（待核實）{int(counts.get(PUBLIC, 0))} 項、"
        f"示範假設 {int(counts.get(DEMO, 0))} 項。"
        "所有示範假設都可以在左側調整；取得合作業者報價、信託商品條件與銀行內部成本後，應逐項替換。"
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
        - 初始專案預算 1,850 萬元、目標客群 55–65 歲、預計收入類型。

        **模型示範假設**
        - 勞保年金、醫療與失能、房東成本、屋齡折減。
        - 啟動率、客戶成長與流失、獲客成本、服務成本、固定成本、各項收費。
        - 完整清單與來源標示見「假設總表」分頁。

        正式版本應在取得官方統計、合作業者報價、信託商品條件及銀行內部成本估算後，
        更新上述假設。模型輸出只反映輸入條件，不代表永豐銀行或合作業者已承諾相關服務。
        """
    )