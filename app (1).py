import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from functools import lru_cache
from pathlib import Path

# ============================================================
# 頁面設定
# ============================================================
st.set_page_config(
    page_title="永豐安心生態圈｜商業可行性分析",
    layout="wide"
)

# ============================================================
# 視覺風格：淺色米白底、酒紅色強調（全站配色；襯線字體只用在前兩個分頁）
# ============================================================
BRAND_WINE = "#8A2A3A"
BRAND_TAN = "#B9906F"
BRAND_SLATE = "#5E6B7A"

GLOBAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;500;600;700&display=swap');
:root{
  --wine:#8A2A3A; --cream:#FBF6F1; --paper:#FFFDFB; --line:#E8DDD3;
  --ink:#2A2A2A; --mute:#6B625B;
  --serif:'Noto Serif TC','Noto Serif CJK TC','Source Han Serif TC','Songti TC','PMingLiU',serif;
}
.stApp{background-color:var(--cream);color:var(--ink);}
[data-testid="stHeader"]{background:transparent;}
.stApp h1{font-family:var(--serif);font-weight:600;letter-spacing:.06em;color:var(--ink);}
a{color:var(--wine);}
hr{border-color:var(--line)!important;}
button[role="tab"]{color:var(--mute);}
button[role="tab"][aria-selected="true"]{color:var(--wine)!important;}
[data-baseweb="tab-highlight"]{background-color:var(--wine)!important;}
[data-baseweb="tab-border"]{background-color:var(--line)!important;}
[data-testid="stMetric"]{background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:16px 18px;}
[data-testid="stMetricLabel"] p{color:var(--mute);}
[data-testid="stMetricValue"]{color:var(--wine);}
[data-testid="stExpander"] details{border:1px solid var(--line);border-radius:12px;background:var(--paper);}
[data-testid="stImage"] img{border:1px solid var(--line);border-radius:12px;}
[data-testid="stCaptionContainer"]{color:var(--mute);}
[data-testid="stMetricValue"]{font-family:var(--serif);font-weight:600;}
.stApp h2,.stApp h3,.stApp h4{font-family:var(--serif);font-weight:600;letter-spacing:.06em;line-height:1.4;color:var(--ink);}
.stApp h2{font-size:1.75rem;padding-top:1.6rem;}
.stApp h3{font-size:1.3rem;}
[data-testid="stMarkdownContainer"] p,[data-testid="stCaptionContainer"]{letter-spacing:.02em;line-height:1.8;}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid var(--line);border-radius:12px;}
[data-testid="stExpander"] summary{font-weight:600;letter-spacing:.03em;}
button[role="tab"] p{letter-spacing:.04em;font-weight:500;}
/* 數值太長時允許換行，不截斷 */
[data-testid="stMetricValue"],[data-testid="stMetricValue"] *,[data-testid="stMetricLabel"] *,[data-testid="stMetricDelta"],[data-testid="stMetricDelta"] *{white-space:normal!important;overflow:visible!important;text-overflow:clip!important;overflow-wrap:anywhere;line-height:1.35;}
[data-testid="stMetricValue"]{font-size:clamp(1.3rem,1rem + .9vw,1.9rem);}
/* 分頁標籤太多時自動換行，不用左右捲動 */
[data-baseweb="tab-list"]{flex-wrap:wrap!important;overflow:visible!important;row-gap:0;}
[data-baseweb="tab-list"] button[role="tab"]{flex:0 0 auto;}

.sec{margin:2.8rem 0 1.2rem 0;}
.sec-eyebrow{font-size:.74rem;letter-spacing:.28em;color:var(--wine);margin-bottom:.5rem;}
.sec-title{font-family:var(--serif);font-weight:600;font-size:1.9rem;letter-spacing:.08em;line-height:1.4;color:var(--ink);margin:0;}
.sec-lead{color:var(--mute);line-height:1.9;letter-spacing:.02em;margin:.7rem 0 0 0;max-width:760px;}
.sec-rule{width:40px;height:2px;background:var(--wine);margin:1rem 0 0 0;}

.hero{padding:2.8rem 0 2rem 0;border-bottom:1px solid var(--line);}
.hero .hero-en{font-size:.78rem;letter-spacing:.32em;color:var(--wine);margin-bottom:1.2rem;}
.hero .hero-h{font-family:var(--serif);font-weight:500;font-size:clamp(2.1rem,1.3rem + 2.6vw,4rem);line-height:1.32;letter-spacing:.055em;margin:0;color:#2E2E32;}
.hero .hero-h .acc{color:#7D3040;}
.hero .hero-rule{width:44px;height:2px;background:#7D3040;margin:1.7rem 0 1.3rem 0;}
.hero .hero-d{max-width:700px;font-size:1rem;line-height:2;letter-spacing:.03em;color:var(--mute);margin:0;}
.hero .hero-p{display:flex;flex-wrap:wrap;gap:1.2rem 0;margin-top:2.4rem;}
.hero .hero-pi{padding:0 2rem;border-left:1px solid var(--line);max-width:300px;}
.hero .hero-pi:first-child{padding-left:0;border-left:none;}
.hero .hero-pi .n{font-family:var(--serif);color:var(--wine);font-size:.95rem;letter-spacing:.12em;}
.hero .hero-pi .t{font-weight:700;color:var(--ink);margin:.2rem 0 .2rem 0;letter-spacing:.04em;}
.hero .hero-pi .s{font-size:.82rem;color:var(--mute);line-height:1.7;}

.res{background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:1.8rem 2.2rem;margin:1.4rem 0;display:flex;align-items:center;gap:2.4rem;flex-wrap:wrap;}
.res .res-num{font-family:var(--serif);font-weight:600;font-size:4.4rem;line-height:1;color:var(--wine);}
.res .res-num span{font-size:1.6rem;margin-left:.15rem;}
.res .res-label{font-size:.76rem;letter-spacing:.2em;color:var(--mute);margin-bottom:.4rem;}
.res .res-text{border-left:1px solid var(--line);padding-left:2.2rem;max-width:560px;}
.res .res-status{font-family:var(--serif);font-size:1.25rem;font-weight:600;letter-spacing:.05em;margin:0 0 .4rem 0;color:var(--ink);}
.res .res-adv{color:var(--mute);line-height:1.8;}
</style>
"""
st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

# 圖表：統一色系、透明背景，並關閉 Streamlit 預設圖表主題
import plotly.io as pio

pio.templates["sinopac_warm"] = go.layout.Template(
    layout=go.Layout(
        colorway=[BRAND_WINE, BRAND_TAN, BRAND_SLATE, "#C98B93", "#6F8F7A", "#D8BFA3"],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#2A2A2A"),
        xaxis=dict(gridcolor="#EFE6DD", linecolor="#D9CCBF", zerolinecolor="#D9CCBF"),
        yaxis=dict(gridcolor="#EFE6DD", linecolor="#D9CCBF", zerolinecolor="#D9CCBF"),
        title=dict(font=dict(family="Noto Serif TC, Songti TC, serif", size=16)),
    )
)
pio.templates.default = "plotly+sinopac_warm"

_st_plotly_chart = st.plotly_chart


def _brand_plotly_chart(fig, *args, **kwargs):
    kwargs.setdefault("theme", None)
    try:
        return _st_plotly_chart(fig, *args, **kwargs)
    except TypeError:
        kwargs.pop("theme", None)
        return _st_plotly_chart(fig, *args, **kwargs)


st.plotly_chart = _brand_plotly_chart

st.title("永豐安心生態圈")
st.caption(
    "智慧信託、房產租金與退休現金流整合分析｜"
    "客戶端退休可行性與銀行端商業可行性"
)

# ============================================================
# 共用工具：金額格式與時間軸
# ============================================================
MOVE_IN_AGE = 70      # 入住養生村年齡（Model A 與 Model B 共用）
MODEL_END_AGE = 95    # 模擬終止年齡


ASSET_DIR = Path(__file__).resolve().parent / "assets"


def show_asset_image(filename, caption=None):
    """顯示 assets 資料夾內的圖片；找不到檔案回傳 False（由呼叫端決定備援畫面）。"""
    path = ASSET_DIR / filename

    if not path.exists():
        return False

    try:
        st.image(str(path), caption=caption, use_container_width=True)
    except TypeError:
        st.image(str(path), caption=caption, use_column_width=True)

    return True


def section_head(eyebrow, title, lead=None, lead_gap=None):
    """前兩個分頁共用的區塊標題：英文小標、襯線大標、細線、說明。"""
    gap = f" style='margin-top:{lead_gap}'" if lead_gap else ""
    lead_html = f"<p class='sec-lead'{gap}>{lead}</p>" if lead else ""
    st.markdown(
        f"<div class='sec'><div class='sec-eyebrow'>{eyebrow}</div>"
        f"<div class='sec-title'>{title}</div><div class='sec-rule'></div>{lead_html}</div>",
        unsafe_allow_html=True
    )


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


@lru_cache(maxsize=256)
def _dca_path(monthly, annual_return, fee_rate, min_fee, months):
    """
    逐月計算定期定額累積餘額與累積收費。
    月底投入；管理費 = max(餘額 × 年費率 ÷ 12, 每月最低收費)，由信託專戶扣除。
    """
    r = (1 + annual_return) ** (1 / 12) - 1
    balance = np.zeros(months + 1)
    cum_fee = np.zeros(months + 1)
    b, c = 0.0, 0.0

    for m in range(1, months + 1):
        b = b * (1 + r) + monthly
        fee = 0.0

        if (fee_rate > 0 or min_fee > 0) and b > 0:
            fee = min(max(fee_rate * b / 12, min_fee), b)

        b -= fee
        c += fee
        balance[m] = b
        cum_fee[m] = c

    return balance, cum_fee


def dca_balance(monthly, annual_return, years, fee_rate=0.0, min_fee=0.0):
    """
    每月定期定額投入的累積餘額（扣除累積期信託管理費後）。
    years 可以是數字或陣列；小於 0 時視為 0。
    """
    balance, _ = _dca_path(
        float(monthly), float(annual_return),
        float(fee_rate), float(min_fee), 600
    )
    n = np.maximum(np.asarray(years, dtype=float), 0.0) * 12
    return np.interp(n, np.arange(601), balance)


def dca_cum_fee(monthly, annual_return, years, fee_rate=0.0, min_fee=0.0):
    """簽約後累積期內已支付的信託管理費（累計）。"""
    _, cum_fee = _dca_path(
        float(monthly), float(annual_return),
        float(fee_rate), float(min_fee), 600
    )
    n = np.maximum(np.asarray(years, dtype=float), 0.0) * 12
    return np.interp(n, np.arange(601), cum_fee)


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
    trust_fee_rate,
    trust_min_fee,
    service_fee_monthly,
    months
):
    """逐月滾動現金流與備用金。回傳各項逐月序列。"""

    age_axis = MOVE_IN_AGE + np.arange(months) / 12

    series_names = [
        "net_cash_flow", "reserve_fund", "shortfall", "rent_income",
        "pension_income", "sc_expense", "living_expense", "management_fee",
        "landlord_cost", "health_expense", "trust_fee", "service_fee"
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

        # 銀行費用由專戶負擔：管理費 = max(餘額 × 費率 ÷ 12, 每月最低收費)，
        # 另可加收月服務費；備用金用完後即無法收取
        trust_fee_paid = 0.0
        service_fee_paid = 0.0

        if reserve > 0:
            trust_fee_paid = min(
                max(trust_fee_rate * reserve / 12, trust_min_fee),
                reserve
            )
            service_fee_paid = min(
                service_fee_monthly, reserve - trust_fee_paid
            )

        monthly_flow = (
            gross_rent
            - management_fee
            - landlord_cost
            - sc_expense
            - living_expense
            - health_expense
            - trust_fee_paid
            - service_fee_paid
            + pension_income
        )

        s["net_cash_flow"][m] = monthly_flow
        s["rent_income"][m] = gross_rent
        s["management_fee"][m] = management_fee
        s["landlord_cost"][m] = landlord_cost
        s["sc_expense"][m] = sc_expense
        s["living_expense"][m] = living_expense
        s["health_expense"][m] = health_expense
        s["trust_fee"][m] = trust_fee_paid
        s["service_fee"][m] = service_fee_paid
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
    trust_fee_rate=0.0,
    trust_min_fee=0.0,
    service_fee_monthly=0.0,
    compute_required=True,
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

    銀行費用（由客戶專戶負擔）：
    - 信託管理費 = max(餘額 × trust_fee_rate ÷ 12, trust_min_fee)，每月由專戶扣除。
    - service_fee_monthly：入住後每月額外服務費，名目固定。
    - 銀行費用只能從尚有餘額的專戶收取；備用金用完後不再收取。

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
        trust_fee_rate=trust_fee_rate,
        trust_min_fee=trust_min_fee,
        service_fee_monthly=service_fee_monthly,
        months=months
    )

    result = _simulate_core(current_reserve=current_reserve, **core_args)

    cumulative_flow = np.cumsum(result["net_cash_flow"])

    # 避免整個模擬期間出現未覆蓋缺口所需的最低初始備用金
    required_zero_return = max(0.0, -float(cumulative_flow.min()))

    no_balance_effects = (
        reserve_return == 0
        and trust_fee_rate == 0
        and trust_min_fee == 0
        and service_fee_monthly == 0
    )

    if not compute_required:
        required_initial_reserve = float("nan")
    elif no_balance_effects:
        required_initial_reserve = required_zero_return
    else:
        # 備用金有報酬或費用與餘額有關時，以二分法求最低初始備用金
        low, high = 0.0, required_zero_return + 1.0

        for _ in range(30):
            probe = _simulate_core(current_reserve=high, **core_args)

            if probe["shortfall"].sum() <= 1e-6:
                break

            high *= 2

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
        "trust_fee": result["trust_fee"],
        "service_fee": result["service_fee"],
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
    price_basis_current,
    upfront_fee=0.0,
    acc_fee_rate=0.0,
    acc_min_fee=0.0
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
            dca_balance(
                dca_monthly, dca_return, years_to_move_in,
                acc_fee_rate, acc_min_fee
            )
        ) - upfront_fee
        pool_initial = round(max(pool_initial, 0.0), -2)

        pre_years = years_to_move_in if price_basis_current else 0

        result = simulate_retirement(
            current_reserve=pool_initial,
            compute_required=False,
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
            "fee": np.concatenate((
                [result["trust_fee"][0]],
                result["trust_fee"]
            )),
            "svc": np.concatenate((
                [result["service_fee"][0]],
                result["service_fee"]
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
    float_days,
    acc_fee_rate=0.0,
    acc_min_fee=0.0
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
        dca_balance(dca_monthly, dca_return, tenure, acc_fee_rate, acc_min_fee),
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

    # 入住後每月實際收到的信託管理費與月服務費（備用金未耗盡才收得到）
    fee_month = np.where(
        retired, np.interp(age, curve["x"], curve["fee"]), 0.0
    )
    svc_month = np.where(
        retired, np.interp(age, curve["x"], curve["svc"]), 0.0
    )

    # 累積期內已支付的信託管理費（70 歲後不再增加）
    tenure_acc = np.minimum(tenure, MOVE_IN_AGE - (age - tenure))
    acc_cum_fee = dca_cum_fee(
        dca_monthly, dca_return, tenure_acc, acc_fee_rate, acc_min_fee
    )

    return dca, pool, float_fund, fee_month, svc_month, acc_cum_fee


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
    service_fee_monthly,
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
    acc_fee_rate,
    acc_min_fee,
    trust_min_fee,
    other_savings,
    include_float,
    float_days,
    float_spread,
    a_base,
    price_basis_current,
    ramp=False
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

    收入：簽約費（啟動戶、可打折）、入住後信託管理費（max(餘額×費率, 每月最低收費)）
    與存款利差（備用金池）、累積期信託管理費、豐存股手續費、包租代管轉介、入住後月服務費、租金過水利差。

    成本：每年固定營運成本、新簽約戶獲客成本、每戶年服務成本；
    初始投入依 dev_years 分年支出，並計算折現後的 NPV。
    """

    sign_ages = list(range(int(sign_age_min), int(sign_age_max) + 1))
    share = 1.0 / len(sign_ages)

    # 銀行收的費用由客戶專戶負擔：管理費依餘額扣除、月服務費固定扣除、
    # 簽約費在入住時一次扣除，使客戶端缺口與銀行端收入一致
    a_eff = {
        **a_base,
        "trust_fee_rate": trust_mgmt_fee_rate,
        "trust_min_fee": trust_min_fee,
        "service_fee_monthly": service_fee_monthly
    }

    curve_of_age = build_reserve_curves(
        sign_ages, dca_monthly, dca_return, other_savings,
        a_eff, price_basis_current,
        upfront_fee=trust_setup_fee * (1 - setup_fee_discount),
        acc_fee_rate=acc_fee_rate,
        acc_min_fee=acc_min_fee
    )

    Y = int(years)
    project_years = np.arange(1, Y + 1)

    if ramp:
        # 成長路徑：第 1 年 start_new；第 2–5 年由 1.5×start_new 線性爬升到 annual_add×5/6；
        # 第 6 年起 annual_add（200 → 300…500 → 600 戶／年時，與流程圖一致）
        ramp_lo, ramp_hi = start_new * 1.5, annual_add * 5 / 6
        signups_by_year = np.array(
            [start_new if y == 1
             else ramp_lo + (ramp_hi - ramp_lo) * (y - 2) / 3 if y <= 5
             else annual_add
             for y in project_years],
            dtype=float
        )
    else:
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
    avg_fee = np.zeros(Y)
    avg_svc = np.zeros(Y)
    acc_fee_revenue = np.zeros(Y)
    end_accumulating = np.zeros(Y)
    end_retired = np.zeros(Y)
    accumulating_customer_months = np.zeros(Y)
    retired_average_customers = np.zeros(Y)

    for a0 in sign_ages:
        curve = curve_of_age[a0]

        dca_g, pool_g, float_g, fee_g, svc_g, acc_g = customer_lifecycle(
            a0 + tenure_grid, tenure_grid, curve,
            dca_monthly, dca_return, include_float, float_days,
            acc_fee_rate, acc_min_fee
        )

        d_end = np.interp(tenure_end, tenure_grid, dca_g)
        p_end = np.interp(tenure_end, tenure_grid, pool_g)
        f_end = np.interp(tenure_end, tenure_grid, float_g)
        d_start = np.interp(tenure_start, tenure_grid, dca_g)
        p_start = np.interp(tenure_start, tenure_grid, pool_g)
        f_start = np.interp(tenure_start, tenure_grid, float_g)
        fee_end = np.interp(tenure_end, tenure_grid, fee_g)
        fee_start = np.interp(tenure_start, tenure_grid, fee_g)
        svc_end = np.interp(tenure_end, tenure_grid, svc_g)
        svc_start = np.interp(tenure_start, tenure_grid, svc_g)
        acc_end = np.interp(tenure_end, tenure_grid, acc_g)
        acc_start = np.interp(tenure_start, tenure_grid, acc_g)

        s_end = survivors_end * share
        s_start = survivors_start * share
        s_avg = survivors_avg * share

        end_dca += (s_end * d_end).sum(axis=1)
        end_pool += (s_end * p_end).sum(axis=1)
        end_float += (s_end * f_end).sum(axis=1)

        avg_dca += ((s_start * d_start + s_end * d_end) / 2).sum(axis=1)
        avg_pool += ((s_start * p_start + s_end * p_end) / 2).sum(axis=1)
        avg_float += ((s_start * f_start + s_end * f_end) / 2).sum(axis=1)
        avg_fee += ((s_start * fee_start + s_end * fee_end) / 2).sum(axis=1)
        avg_svc += ((s_start * svc_start + s_end * svc_end) / 2).sum(axis=1)
        acc_fee_revenue += (
            np.where(valid, s_avg * (acc_end - acc_start), 0.0)
        ).sum(axis=1)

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
    management_revenue = avg_fee * 12
    spread_revenue = avg_pool * pool_spread
    dca_fee_revenue = dca_fee_rate * dca_monthly * accumulating_customer_months
    dca_aum_revenue = acc_fee_revenue
    referral_revenue = agent_referral_fee * retired_average_customers
    service_revenue = avg_svc * 12
    float_revenue = avg_float * float_spread

    total_revenue = (
        setup_revenue
        + management_revenue
        + spread_revenue
        + dca_fee_revenue
        + dca_aum_revenue
        + referral_revenue
        + service_revenue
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
        "累積期信託管理費": dca_aum_revenue,
        "包租代管轉介收入": referral_revenue,
        "入住後月服務費": service_revenue,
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
# 客戶版機率模擬：把 Model A 的逐月邏輯向量化，一次跑 N 條隨機路徑
# ============================================================
N_MC = 2000
MC_SEED = 2026

# 不確定性大小（示範假設；無資料支持，僅用來呈現「結果有區間」）
MC_NOISE = dict(
    rent_level_sd=0.15,     # 租金水準（對數常態，平均不變）
    rent_growth_sd=0.01,    # 租金年成長率的偏差（每條路徑固定）
    inflation_sd=0.005,     # 通膨的偏差
    sc_growth_sd=0.01,      # 養生村月費成長率的偏差
    medical_sd=0.5,         # 醫療費用水準（對數常態，平均不變，右尾厚）
    care_age_sd=5.0,        # 開始需要失能照護的年齡偏差（歲）
)


@lru_cache(maxsize=512)
def run_mc(current_reserve, kw_items, noise=True, n=N_MC, seed=MC_SEED):
    """
    與 _simulate_core 相同的逐月規則，但租金水準、空租月數、成長率、
    醫療費用、失能起始年齡改為隨機。noise=False 時應與 _simulate_core 完全一致。
    回傳（皆為小型陣列，可快取）：
      surv[m]  = 到第 m 個月（含）仍未出現缺口的路徑比例
      p10/p50/p90 = 各月備用金餘額百分位
      first_gap_age = 出現缺口的路徑的首次缺口年齡（中位數；無則 None）
    """
    kw = dict(kw_items)
    months = int(kw.get("months", 300))
    years_n = months // 12 + 1
    rng = np.random.default_rng(seed)

    def lognorm_mean1(sd):
        return np.exp(rng.normal(-sd * sd / 2, sd, n))

    if noise:
        rent_mult = lognorm_mean1(MC_NOISE["rent_level_sd"])
        rent_g = kw["rent_growth"] + rng.normal(0, MC_NOISE["rent_growth_sd"], n)
        infl = kw["inflation"] + rng.normal(0, MC_NOISE["inflation_sd"], n)
        sc_g = kw["sc_growth"] + rng.normal(0, MC_NOISE["sc_growth_sd"], n)
        med_mult = lognorm_mean1(MC_NOISE["medical_sd"])
        care_start = np.clip(
            rng.normal(kw["care_extra_start_age"], MC_NOISE["care_age_sd"], n),
            MOVE_IN_AGE, 100
        )
        vac = np.minimum(
            12, rng.poisson(max(kw["vacancy_months"], 0.0), (n, years_n))
        ).astype(float)
    else:
        rent_mult = np.ones(n)
        rent_g = np.full(n, kw["rent_growth"])
        infl = np.full(n, kw["inflation"])
        sc_g = np.full(n, kw["sc_growth"])
        med_mult = np.ones(n)
        care_start = np.full(n, float(kw["care_extra_start_age"]))
        vac = np.full((n, years_n), float(kw["vacancy_months"]))

    mr = (1 + kw["reserve_return"]) ** (1 / 12) - 1
    big_month = int(round((kw["big_medical_age"] - MOVE_IN_AGE) * 12))

    reserve = np.full(n, float(current_reserve))
    hist = np.zeros((n, months), dtype=np.float32)
    first_gap = np.full(n, np.inf)

    house_rented = kw["house_rented"]
    aging = 1 - kw["rent_aging_discount"]

    for m in range(months):
        year = m // 12
        age_now = MOVE_IN_AGE + m / 12
        t = kw["pre_years"] + year

        contract_active = (
            kw["guarantee_enabled"] and house_rented
            and year < kw["guarantee_term_years"]
        )

        if not house_rented:
            gross = np.zeros(n)
        elif contract_active:
            gs = kw["guarantee_default_start_month"]
            gm = kw["guarantee_default_months"]
            in_default = gm > 0 and gs <= m < gs + gm
            gross = np.zeros(n) if in_default else np.full(n, kw["guarantee_monthly"])
        else:
            eff = (
                kw["rent_monthly"] * rent_mult
                * (1 + rent_g) ** t * aging ** t
                * (1 - kw["rent_drop_rate"])
            )
            gross = eff * (12 - vac[:, year]) / 12

        mgmt = gross * kw["management_fee_rate"]

        if house_rented:
            landlord = (
                (kw["repair_monthly"] + kw["property_tax_monthly"]) * (1 + infl) ** t
                + gross * kw["rental_tax_rate"]
            )
        else:
            landlord = 0.0

        sc = kw["sc_monthly_fee"] * (1 + sc_g) ** t
        living = kw["living_cost_monthly"] * (1 + infl) ** t

        health = kw["medical_monthly"] * med_mult * (1 + kw["medical_growth"]) ** t
        if kw["care_extra_monthly"] > 0:
            health = health + np.where(
                age_now >= care_start,
                kw["care_extra_monthly"] * (1 + kw["care_growth"]) ** t, 0.0
            )
        if kw["big_medical_cost"] > 0 and m == big_month:
            health = health + (
                kw["big_medical_cost"] * med_mult
                * (1 + kw["medical_growth"]) ** t
            )

        pension = (
            kw["pension_monthly"]
            if kw["include_pension"] and age_now >= kw["pension_start_age"]
            else 0.0
        )

        has_bal = reserve > 0
        fee = np.where(
            has_bal,
            np.minimum(
                np.maximum(kw["trust_fee_rate"] * reserve / 12, kw["trust_min_fee"]),
                reserve
            ),
            0.0
        )
        svc = np.where(
            has_bal,
            np.minimum(kw["service_fee_monthly"], reserve - fee), 0.0
        )

        flow = gross - mgmt - landlord - sc - living - health - fee - svc + pension
        bal = reserve * (1 + mr) + flow

        newly = (bal < 0) & np.isinf(first_gap)
        first_gap[newly] = m
        reserve = np.maximum(0.0, bal)
        hist[:, m] = reserve

    idx = np.arange(months)
    surv = np.array([(first_gap > i).mean() for i in idx])
    failed = np.isfinite(first_gap)
    pct = np.percentile(hist, [10, 50, 90], axis=0)

    return {
        "age_axis": MOVE_IN_AGE + idx / 12,
        "surv": surv,
        "p10": pct[0], "p50": pct[1], "p90": pct[2],
        "success": float(surv[-1]),
        "median_gap_age": (
            float(MOVE_IN_AGE + np.median(first_gap[failed]) / 12)
            if failed.any() else None
        ),
        "n": n,
    }


def mc_prob_to_age(mc, age):
    """撐到指定年齡（不出現缺口）的機率。"""
    i = int(round((age - MOVE_IN_AGE) * 12)) - 1
    i = min(max(i, 0), len(mc["surv"]) - 1)
    return float(mc["surv"][i])


# ============================================================
# 側邊欄：只保留對結果影響最大的核心參數
# ============================================================
st.sidebar.header("核心參數")
st.sidebar.caption(
    "這些是對結論影響最大的參數。其餘假設已設定預設值，收在最下方「進階假設」。"
)

st.sidebar.subheader("客戶端")

sign_age = st.sidebar.slider(
    "客戶簽約年齡（歲）",
    min_value=55,
    max_value=69,
    value=60,
    step=1,
    help="簽約後進入累積期，70 歲入住養生村。"
)

rent_monthly = st.sidebar.number_input(
    "每月租金（元，企劃書基準）",
    min_value=0,
    value=32000,
    step=1000
)

sc_monthly_fee = st.sidebar.number_input(
    "養生村基本月費（元，企劃書基準）",
    min_value=0,
    value=25000,
    step=1000
)

other_savings = st.sidebar.number_input(
    "入住時其他存款（萬元）",
    min_value=0,
    value=160,
    step=10,
    help="客戶自己的現金或存款，不含房屋市值。示範假設，是決定客戶端能否撐到 95 歲的關鍵。"
) * 10000

dca_monthly = st.sidebar.number_input(
    "累積期每月定期定額（元）",
    min_value=0,
    value=10000,
    step=1000,
    help="簽約後到 70 歲每月投入豐存股；Model B 的累積期 AUM 也使用這個數字。"
)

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

st.sidebar.subheader("銀行端：收費")

trust_mgmt_fee_rate = st.sidebar.slider(
    "給付期信託年管理費率（%，計於備用金餘額）",
    min_value=0.0,
    max_value=2.0,
    value=0.2,
    step=0.05,
    help="永豐安養信託 2026 優惠活動：財產給付期年費率 0.2%。由客戶專戶負擔。"
) / 100

trust_min_fee = st.sidebar.number_input(
    "給付期每月最低收費（元）",
    min_value=0,
    value=500,
    step=100,
    help=(
        "永豐安養信託 2026 優惠活動：每月最低收 500 元。"
        "餘額偏低時（例如 300 萬以下）實際收費會由最低收費決定。"
    )
)

service_fee_monthly = st.sidebar.number_input(
    "入住後額外月服務費（元／戶）",
    min_value=0,
    value=0,
    step=100,
    help=(
        "現有安養信託產品沒有這項收費，預設 0。若設定，由客戶專戶每月支付，"
        "備用金用完後即停止收取，並會讓客戶更早出現缺口。"
    )
)

pool_spread = st.sidebar.slider(
    "專戶資金運用利差（%／年）",
    min_value=0.0,
    max_value=2.0,
    value=0.0,
    step=0.1,
    help=(
        "信託財產須與銀行自有財產分別管理，能否產生利差須經法遵確認，"
        "因此預設為 0。這是對銀行 NPV 影響最大的單一參數。"
    )
) / 100

st.sidebar.subheader("銀行端：規模與成本")

custom_start_new = st.sidebar.slider(
    "第 1 年新增簽約戶數",
    min_value=0,
    max_value=500,
    value=50,
    step=5
)

custom_annual_add = st.sidebar.slider(
    "第 2 年起每年新增簽約戶數",
    min_value=0,
    max_value=1000,
    value=200,
    step=10,
    help=(
        "簽約規模是銀行能否攤平固定成本的關鍵。參考：全台安養信託累計受益人約 22.8 萬人"
        "（2026 年 6 月底，年增約 16.9%，約每年新增 3 萬多人；經濟日報報導），"
        "單一銀行的實際簽約量未公開。"
    )
)

sign_age_range = st.sidebar.slider(
    "目標客群簽約年齡區間（歲）",
    min_value=55,
    max_value=70,
    value=(55, 65),
    step=1,
    help="企劃書：55–65 歲。年齡越高，越快進入入住後階段，收入越早進來。"
)
sign_age_min, sign_age_max = sign_age_range

fixed_cost_annual = st.sidebar.number_input(
    "每年固定營運成本（萬元）",
    min_value=0,
    value=150,
    step=10,
    help=(
        "示範假設：此專案新增的人力與系統成本。"
        "若與既有信託或財管團隊共用，可能更低，須由銀行內部確認。"
    )
) * 10000

service_cost_per_customer = st.sidebar.number_input(
    "每戶年服務成本（元）",
    min_value=0,
    value=1500,
    step=500
)

acquisition_cost = st.sidebar.number_input(
    "每位新簽約戶獲客成本（元）",
    min_value=0,
    value=5000,
    step=1000
)

# ============================================================
# 進階假設（預設值已設定，一般不需調整）
# ============================================================
with st.sidebar.expander("進階假設（一般不需調整）", expanded=False):

    st.markdown("**價格與成長**")

    price_basis = st.radio(
        "金額基準",
        [
            "入住時價格",
            "簽約時現價（含簽約至入住期間的成長）"
        ],
        index=0,
        help=(
            "入住時價格：租金、月費、生活費都視為 70 歲入住當下的金額。"
            "簽約時現價：這些金額是簽約當下的行情，到 70 歲前會依各自成長率成長。"
        )
    )
    price_basis_current = price_basis.startswith("簽約時現價")

    rent_growth = st.slider(
        "租金年成長率（%）", 0.0, 5.0, 1.7, 0.1
    ) / 100

    rent_aging_discount = st.slider(
        "老屋租金折減（%／年）", 0.0, 3.0, 0.5, 0.1,
        help="示範假設。"
    ) / 100

    sc_growth = st.slider(
        "養生村月費年成長率（%）", 0.0, 6.0, 3.0, 0.1
    ) / 100

    inflation = st.slider(
        "一般生活費年成長率（%）", 0.0, 6.0, 2.7, 0.1
    ) / 100

    living_cost_monthly = st.number_input(
        "每月基本生活費（元）", min_value=0, value=15000, step=1000
    )

    st.markdown("**資產報酬**")

    dca_return = st.slider(
        "累積期資產年化報酬率（%）", 0.0, 8.0, 3.0, 0.5
    ) / 100

    reserve_return = st.slider(
        "入住後備用金年報酬率（%）", 0.0, 4.0, 0.0, 0.5,
        help="預設 0%（保守）。"
    ) / 100

    st.markdown("**出租與房東成本**")

    management_fee_rate = st.slider(
        "包租代管管理費率（%）", 0.0, 20.0, 10.0, 0.5
    ) / 100

    vacancy_months = st.slider("一般出租每年空租月份", 0, 6, 1, 1)

    rent_drop_rate = st.slider(
        "一般出租租金下降幅度（%）", 0, 50, 0, 5
    ) / 100

    repair_monthly = st.number_input(
        "每月修繕預留金（元）", min_value=0, value=1500, step=500
    )

    property_tax_monthly = st.number_input(
        "每月房屋稅與地價稅（元）", min_value=0, value=2000, step=500
    )

    rental_tax_rate = st.slider(
        "租金所得稅有效稅率（%）", 0.0, 15.0, 3.0, 0.5
    ) / 100

    st.markdown("**醫療與失能**")

    medical_monthly = st.number_input(
        "每月一般醫療自付（元）", min_value=0, value=2000, step=500
    )

    medical_growth = st.slider(
        "醫療費用年成長率（%）", 0.0, 8.0, 3.5, 0.1
    ) / 100

    care_extra_monthly = st.number_input(
        "失能照護加價（元／月）", min_value=0, value=10000, step=1000
    )

    care_extra_start_age = st.slider("失能照護加價開始年齡", 70, 95, 85, 1)

    care_growth = st.slider(
        "照護加價年成長率（%）", 0.0, 8.0, 3.5, 0.1
    ) / 100

    big_medical_cost = st.number_input(
        "一次性大額醫療事件（元）", min_value=0, value=200000, step=50000
    )

    big_medical_age = st.slider("大額醫療事件年齡", 70, 95, 80, 1)

    pension_start_age = st.number_input(
        "勞保年金開始領取年齡",
        min_value=70, max_value=95, value=70, step=1,
        help="模擬從 70 歲入住開始，因此下限為 70。"
    )

    st.markdown("**保證租金契約情境**")

    guarantee_enabled = st.checkbox("啟用保證租金契約情境", value=False)

    guarantee_ratio = st.slider(
        "保證租金為入住日市價的幾成（%）", 60, 100, 85, 1,
        disabled=not guarantee_enabled
    ) / 100

    guarantee_term_years = st.slider(
        "保證租金契約期限（年）", 1, 20, 5, 1,
        disabled=not guarantee_enabled
    )

    guarantee_default_months = st.slider(
        "業者中斷給付月數（0＝不模擬）", 0, 12, 0, 1,
        disabled=not guarantee_enabled
    )

    guarantee_default_year = st.slider(
        "中斷發生在契約第幾年", 1, 20, 3, 1,
        disabled=not guarantee_enabled
    )

    st.markdown("**賣房對照組**")

    house_value = st.number_input(
        "房屋目前市值（萬元）", min_value=0, value=1500, step=100
    ) * 10000

    house_growth = st.slider(
        "房價年成長率（%）", -3.0, 5.0, 1.0, 0.5
    ) / 100

    sale_net_ratio = st.slider(
        "賣房淨得比例（%）", 70, 100, 92, 1
    ) / 100

    st.markdown("**銀行端：專案與收入**")

    projection_years = st.slider(
        "專案預測年數（年）", 5, 40, 20, 1,
        help="入住後的收入集中在後段，年數太短會低估長期收益。"
    )

    initial_investment = st.number_input(
        "初始專案投入（萬元，企劃書）", min_value=0, value=1850, step=50
    ) * 10000

    dev_years = st.slider("初始投入分攤年數（開發期）", 1, 3, 2, 1)

    discount_rate = st.slider("折現率（%）", 0.0, 12.0, 5.0, 0.5) / 100

    annual_cost_saving = st.number_input(
        "每年預估節省的營運成本（萬元）",
        min_value=0, value=0, step=10,
        help="須有自動化前後的作業成本資料才能估算，預設為 0。"
    ) * 10000

    trust_setup_fee = st.number_input(
        "每戶信託簽約費（元）",
        min_value=0, value=0, step=500,
        help=(
            "永豐安養信託 2026 優惠活動：55 歲以上簽約費 0 元（活動至 2026/12/31，"
            "銀行保留變更權利）。優惠結束後的標準費用請向銀行確認。"
        )
    )

    setup_fee_discount = st.slider(
        "簽約費優惠折扣（%）", 0, 100, 0, 10
    ) / 100

    acc_fee_rate = st.slider(
        "累積期信託年管理費率（%，存款＋理財商品）", 0.0, 1.0, 0.15, 0.05,
        help="永豐安養信託 2026 優惠活動：資金累積期（存款＋理財商品）年費率 0.15%。"
    ) / 100

    acc_min_fee = st.number_input(
        "累積期每月最低收費（元）", min_value=0, value=500, step=100,
        help="永豐安養信託 2026 優惠活動：每月最低收 500 元。純存款方案費率為 0%。"
    )

    agent_referral_fee = st.number_input(
        "每戶包租代管轉介年收入（元，入住後）",
        min_value=0, value=2000, step=500
    )

    dca_fee_rate = st.slider(
        "豐存股手續費率（占投入金額 %）", 0.0, 0.5, 0.10, 0.05
    ) / 100

    activation_rate = st.slider(
        "簽約後實際啟動率（%）", 10, 100, 70, 5,
        help="零成本預開戶會有休眠戶；只有啟動戶才有 AUM 與收入。示範假設。"
    ) / 100

    custom_drop_rate = st.slider(
        "啟動戶每年流失率（%）", 0.0, 20.0, 5.0, 0.5
    ) / 100

# 不在介面上開放調整的固定設定
include_float = False      # 租金過水短期停留資金，不納入
float_days = 15
float_spread = 0.005

st.sidebar.caption(
    "初始投入 1,850 萬元、租金 32,000 元及養生村月費 25,000 元來自企劃書。"
    "其餘多為示範假設，完整標示見「假設總表」分頁。"
)

# ============================================================
# 由側邊欄推導的共用設定
# ============================================================
years_to_move_in = MOVE_IN_AGE - sign_age
pre_years_a = years_to_move_in if price_basis_current else 0

dca_at_move_in = float(
    dca_balance(
        dca_monthly, dca_return, years_to_move_in,
        acc_fee_rate, acc_min_fee
    )
)

acc_fee_total = float(
    dca_cum_fee(
        dca_monthly, dca_return, years_to_move_in,
        acc_fee_rate, acc_min_fee
    )
)

setup_fee_paid = trust_setup_fee * (1 - setup_fee_discount)

# 入住時備用金 = 其他存款 + 累積期定期定額累積資產 − 簽約費
current_reserve = max(other_savings + dca_at_move_in - setup_fee_paid, 0.0)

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
    reserve_return=reserve_return,
    trust_fee_rate=trust_mgmt_fee_rate,
    trust_min_fee=trust_min_fee,
    service_fee_monthly=service_fee_monthly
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
    service_fee_monthly=service_fee_monthly,
    trust_min_fee=trust_min_fee,
    acc_fee_rate=acc_fee_rate,
    acc_min_fee=acc_min_fee,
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
tab_journey, tab_client, tab_arch, tab_a, tab_b, tab_assump = st.tabs([
    "方案流程與使用者旅程",
    "退休預評｜我的退休撐得住嗎",
    "系統架構",
    "Model A｜退休現金流詳細分析",
    "Model B｜銀行商業可行性",
    "假設總表"
])

# ============================================================
# 客戶預評：給客戶看的「我的退休撐得住嗎」
# ============================================================
with tab_client:

    st.markdown("<div class='scope-front'></div>", unsafe_allow_html=True)
    section_head(
        "RETIREMENT CHECK",
        "退休預評｜我的退休撐得住嗎",
        "輸入 6 項基本資料，系統會模擬幾千種「租金、空租、醫療、失能」不同走向的退休人生，"
        "告訴你備用金能撐到幾歲的機率、哪些養生村住得起，以及怎麼調整最有效。"
        "本頁為規則式模擬原型，不是核貸或投資建議；其餘假設沿用「假設總表」。"
    )

    c1, c2, c3 = st.columns(3)

    cl_age = c1.slider("目前年齡", 50, 65, 55, 1, key="cl_age")
    cl_rent = c2.number_input(
        "房屋預估每月租金（元）", min_value=0, max_value=200000,
        value=32000, step=1000, key="cl_rent"
    )
    cl_fee = c3.number_input(
        "想入住的養生村月費（元）", min_value=0, max_value=150000,
        value=25000, step=1000, key="cl_fee"
    )

    c4, c5, c6 = st.columns(3)

    cl_savings_wan = c4.number_input(
        "目前可動用存款（萬元）", min_value=0, max_value=5000,
        value=160, step=10, key="cl_savings"
    )
    cl_dca = c5.number_input(
        "每月可定期定額（元）", min_value=0, max_value=200000,
        value=10000, step=1000, key="cl_dca"
    )
    cl_pension = c6.number_input(
        "預估每月勞保年金（元，沒有請填 0）", min_value=0, max_value=100000,
        value=19200, step=1000, key="cl_pension"
    )

    cl_years = max(MOVE_IN_AGE - cl_age, 0)
    cl_pre_years = cl_years if price_basis_current else 0

    def cl_build(fee=None, dca=None, extra_savings=0.0, deposit=0.0, **over):
        """組出一組試算：回傳（入住時備用金, 累積期資產, 引擎參數）。"""
        dca_v = cl_dca if dca is None else dca
        bal = float(dca_balance(
            dca_v, dca_return, cl_years, acc_fee_rate, acc_min_fee
        ))
        reserve0 = max(
            cl_savings_wan * 10000 + extra_savings + bal - deposit, 0.0
        )
        base = {
            **a_base,
            "rent_monthly": float(cl_rent),
            "sc_monthly_fee": float(cl_fee if fee is None else fee),
            "include_pension": cl_pension > 0,
            "pension_monthly": float(cl_pension),
            **over,
        }
        return reserve0, bal, resolve_a_kwargs(base, cl_pre_years)

    def cl_p(**kw_args):
        """某組設定下的機率模擬結果。"""
        r0, _, kw = cl_build(**kw_args)
        return run_mc(float(round(r0)), tuple(sorted(kw.items())))

    def cl_light(p):
        return "🟢" if p >= 0.8 else ("🟡" if p >= 0.5 else "🔴")

    # ---------------- 目前設定的結果 ----------------
    cl_reserve0, cl_dca_bal, cl_kw = cl_build()
    cl_det = simulate_retirement(current_reserve=cl_reserve0, **cl_kw)
    mc0 = cl_p()

    p85 = mc_prob_to_age(mc0, 85)
    p90 = mc_prob_to_age(mc0, 90)
    p95 = mc0["success"]

    if p95 >= 0.8:
        res_status = "🟢 把握度高"
        res_adv = "仍建議為醫療與修繕保留緩衝。"
    elif p95 >= 0.5:
        res_status = "🟡 有一半以上的機會"
        res_adv = "高齡階段仍有明顯風險，可參考下方的補救建議。"
    else:
        res_status = "🔴 多數情境下，備用金會在 95 歲前用完"
        res_adv = (
            (
                f"出現缺口的情境中，中位數約在 {mc0['median_gap_age']:.0f} 歲。"
                if mc0["median_gap_age"] else ""
            )
            + "請參考下方的補救建議。"
        )

    st.markdown(
        "<div class='res'>"
        "<div><div class='res-label'>備用金撐到 95 歲的機率</div>"
        f"<div class='res-num'>{p95 * 100:.0f}<span>%</span></div></div>"
        f"<div class='res-text'><div class='res-status'>{res_status}</div>"
        f"<div class='res-adv'>{res_adv}</div></div>"
        "</div>",
        unsafe_allow_html=True
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("撐到 85 歲", f"{p85 * 100:.0f}%")
    k2.metric("撐到 90 歲", f"{p90 * 100:.0f}%")
    k3.metric("撐到 95 歲", f"{p95 * 100:.0f}%")
    k4.metric(
        f"{MOVE_IN_AGE} 歲入住時備用金",
        f"{cl_reserve0 / 10000:,.0f} 萬元",
        help=(
            f"其他存款 {cl_savings_wan:,.0f} 萬 ＋ 累積期資產 "
            f"{cl_dca_bal / 10000:,.0f} 萬（已扣累積期費用）"
        )
    )

    if cl_det["first_gap_age"] is None:
        det_text = "標準情境（不含隨機）：95 歲前無缺口。"
    else:
        det_text = (
            f"標準情境（不含隨機）：約 {cl_det['first_gap_age']:.0f} 歲出現缺口，"
            f"要撐到 95 歲需要入住備用金約 "
            f"{cl_det['required_initial_reserve'] / 10000:,.0f} 萬元。"
        )
    st.caption(det_text)

    ch1, ch2 = st.columns(2)

    ages_mc = mc0["age_axis"]

    fan = go.Figure()
    fan.add_trace(go.Scatter(
        x=ages_mc, y=mc0["p90"] / 10000, mode="lines",
        line=dict(width=0), showlegend=False, hoverinfo="skip"
    ))
    fan.add_trace(go.Scatter(
        x=ages_mc, y=mc0["p10"] / 10000, mode="lines",
        line=dict(width=0), fill="tonexty", fillcolor="rgba(138,42,58,0.14)", name="中間 80% 的情境"
    ))
    fan.add_trace(go.Scatter(
        x=ages_mc, y=mc0["p50"] / 10000, mode="lines",
        name="中位數", line=dict(width=3, color=BRAND_WINE)
    ))
    fan.add_trace(go.Scatter(
        x=cl_det["age_axis"], y=cl_det["reserve_fund"] / 10000, mode="lines",
        name="標準情境", line=dict(width=2, dash="dash", color=BRAND_TAN)
    ))
    fan.update_layout(
        title="入住後備用金餘額（萬元）",
        xaxis_title="年齡", yaxis_title="萬元",
        height=360, margin=dict(l=10, r=10, t=50, b=10),
        legend=dict(orientation="h", y=-0.25)
    )
    ch1.plotly_chart(fan, use_container_width=True, theme=None)

    sv = go.Figure()
    sv.add_trace(go.Scatter(
        x=ages_mc, y=mc0["surv"] * 100, mode="lines",
        name="備用金尚未出現缺口的比例", line=dict(width=3, color=BRAND_WINE),
        fill="tozeroy", fillcolor="rgba(138,42,58,0.08)"
    ))
    sv.update_layout(
        title="各年齡仍有備用金的機率（%）",
        xaxis_title="年齡", yaxis_title="%",
        yaxis=dict(range=[0, 100]),
        height=360, margin=dict(l=10, r=10, t=50, b=10),
        showlegend=False
    )
    ch2.plotly_chart(sv, use_container_width=True, theme=None)

    # ---------------- 養生村配對 ----------------
    section_head("MATCHING", "哪些養生村住得起")
    st.caption(
        "以你填的租金、存款、定期定額、勞保年金，逐間試算「撐到 95 歲的機率」。"
        "機率已先扣除保證金（保守起見，未計退還）。"
        "園區價位為公開資料整理的參考值，會調整，請以園區公告與契約為準。"
    )

    # (名稱, 地區, 月費低, 月費高, 保證金低, 保證金高, 保證金說明, 備註)
    VILLAGES = [
        ("和順居", "台南", 22200, 22200, 26400, 26400, "2.6 萬", "台南市民優先；含管理費與伙食"),
        ("長庚養生文化村", "桃園龜山", 27500, 47800, 250000, 340000, "25–34 萬", "60 歲以上、可自理；雙人另加"),
        ("潤福生活新象", "新北淡水", 27900, 27900, 7000000, 15000000, "700–1,500 萬（押租金）", "50 歲以上；押租金依房型"),
        ("樂陶居中和館", "新北中和", 29000, 48500, 58000, 97000, "約 2 個月租賃暨服務費", "55 歲以上、可自理"),
        ("合勤健康共生宅", "台中烏日", 45000, 45000, 0, 0, "未列／依契約", "月費起算，不含管理、伙食、水電"),
        ("好好園館", "台中沙鹿", 51000, 59800, 0, 0, "未列／依契約", "需試住與評估"),
        ("亞洲健康智慧園區", "新竹關西", 60000, 60000, 300000, 300000, "30 萬", "住宿費約 6 萬，伙食水電另計"),
        ("一里雲村", "新竹新埔", 68000, 68000, 0, 0, "未列／依契約", "單人觀景房起，含三餐"),
    ]

    village_rows = []
    for v_name, v_region, f_lo, f_hi, d_lo, d_hi, d_text, v_note in VILLAGES:
        p_lo = cl_p(fee=f_lo, deposit=d_lo)["success"]
        p_hi = p_lo if (f_hi == f_lo and d_hi == d_lo) else cl_p(fee=f_hi, deposit=d_hi)["success"]

        if f_lo == f_hi:
            fee_text = f"{f_lo:,}"
            prob_text = f"{p_lo * 100:.0f}%"
            light_text = cl_light(p_lo)
        else:
            fee_text = f"{f_lo:,}–{f_hi:,}"
            prob_text = (
                f"{p_lo * 100:.0f}%"
                if round(p_hi * 100) == round(p_lo * 100)
                else f"{p_hi * 100:.0f}%–{p_lo * 100:.0f}%"
            )
            light_text = f"{cl_light(p_hi)}～{cl_light(p_lo)}" if cl_light(p_hi) != cl_light(p_lo) else cl_light(p_lo)

        if d_hi > cl_reserve0:
            d_text = d_text + "（⚠ 超過入住備用金）"

        village_rows.append({
            "園區": v_name,
            "地區": v_region,
            "月費（元，低標–高標房型）": fee_text,
            "保證金／押金": d_text,
            "撐到 95 歲機率（高標–低標）": prob_text,
            "判斷": light_text,
            "備註": v_note,
        })

    st.dataframe(pd.DataFrame(village_rows), use_container_width=True, hide_index=True)
    st.caption(
        "來源：TVBS 健康 2026/7 整理的園區公開資料；未列入月費未公開或只提供洽詢的園區。"
        "🟢 ≥80%、🟡 50–80%、🔴 <50%（門檻為示範設定）。"
    )

    # ---------------- 補救建議 ----------------
    section_head("NEXT STEPS", "怎麼調整最有效")

    cl_target_pct = st.slider(
        "我希望有幾成把握撐到 95 歲", 50, 95, 80, 5, key="cl_target"
    )
    cl_target = cl_target_pct / 100

    def need_dca(v):
        return cl_p(dca=v)["success"] - cl_target

    def need_fee(v):
        return cl_p(fee=100000 - v)["success"] - cl_target

    def need_cash(v):
        return cl_p(extra_savings=v)["success"] - cl_target

    s_dca, v_dca = solve_minimum(need_dca, 0.0, 150000.0, iterations=11)
    s_fee, v_fee = solve_minimum(need_fee, 0.0, 100000.0, iterations=11)
    s_cash, v_cash = solve_minimum(need_cash, 0.0, 30_000_000.0, iterations=11)

    m1, m2, m3 = st.columns(3)

    if s_dca == "已達成":
        m1.metric(f"{cl_target_pct}% 把握：每月最低需存", "目前已足夠")
    elif s_dca == "可達成":
        m1.metric(f"{cl_target_pct}% 把握：每月最低需存", f"{v_dca:,.0f} 元")
    else:
        m1.metric(f"{cl_target_pct}% 把握：每月最低需存", "每月 15 萬仍不足")

    if s_fee == "無法達成":
        m2.metric(f"{cl_target_pct}% 把握：月費上限", "即使免月費仍不足")
    else:
        m2.metric(f"{cl_target_pct}% 把握：月費上限", f"{100000 - v_fee:,.0f} 元")

    if s_cash == "已達成":
        m3.metric(f"{cl_target_pct}% 把握：需再多備", "目前已足夠")
    elif s_cash == "可達成":
        m3.metric(f"{cl_target_pct}% 把握：需再多備", f"{v_cash / 10000:,.0f} 萬元")
    else:
        m3.metric(f"{cl_target_pct}% 把握：需再多備", "3,000 萬仍不足")

    house_at_move_in_cl = house_value * ((1 + house_growth) ** cl_years)
    sale_cl = house_at_move_in_cl * sale_net_ratio

    levers = [
        ("每月多存 5,000 元", dict(dca=cl_dca + 5000)),
        ("每月多存 10,000 元", dict(dca=cl_dca + 10000)),
        ("一次多備 100 萬元存款", dict(extra_savings=1_000_000)),
        ("養生村月費降 5,000 元", dict(fee=max(cl_fee - 5000, 0))),
        (
            f"簽保證租金（月租＝市價 {guarantee_ratio * 100:.0f}%，{guarantee_term_years} 年）",
            dict(guarantee_enabled=True)
        ),
        (
            f"賣掉房子（淨得約 {sale_cl / 10000:,.0f} 萬，失去房產與繼承）",
            dict(extra_savings=sale_cl, house_rented=False)
        ),
    ]

    lever_rows = []
    for l_name, l_args in levers:
        p_l = cl_p(**l_args)["success"]
        lever_rows.append((l_name, p_l))

    lever_rows.sort(key=lambda x: -x[1])

    lever_df = pd.DataFrame({
        "調整方式": ["目前設定"] + [n for n, _ in lever_rows],
        "撐到 95 歲機率": [f"{p95 * 100:.0f}%"] + [f"{p * 100:.0f}%" for _, p in lever_rows],
        "變化": ["—"] + [f"{(p - p95) * 100:+.0f} 個百分點" for _, p in lever_rows],
        "判斷": [cl_light(p95)] + [cl_light(p) for _, p in lever_rows],
    })
    st.dataframe(lever_df, use_container_width=True, hide_index=True)
    st.caption(
        "每一列都是「只改這一項、其他不變」的結果。"
        "保證租金會把租金打折，換來不會空租，平均效果可能不升反降，但風險較小。"
        "賣房只用於對照：賣掉後沒有租金收入與房屋成本，並失去房產與繼承。"
    )

    with st.expander("入住第 1 個月的錢怎麼流（標準情境）"):
        flow_rows = [
            ("房租收入（已扣空租）", cl_det["rent_income"][0]),
            ("勞保年金", cl_det["pension_income"][0]),
            ("代管費", -cl_det["management_fee"][0]),
            ("房屋持有成本（修繕、稅）", -cl_det["landlord_cost"][0]),
            ("養生村月費", -cl_det["sc_expense"][0]),
            ("生活費", -cl_det["living_expense"][0]),
            ("醫療自付", -cl_det["health_expense"][0]),
            ("信託管理費", -cl_det["trust_fee"][0]),
        ]
        flow_rows.append(("本月淨額", sum(v for _, v in flow_rows)))

        st.dataframe(
            pd.DataFrame(
                {"項目": [k for k, _ in flow_rows],
                 "金額（元／月）": [f"{v:,.0f}" for _, v in flow_rows]}
            ),
            use_container_width=True, hide_index=True
        )

    with st.expander("機率怎麼算、有什麼限制"):
        st.markdown(
            f"""
            - 以 {mc0['n']:,} 條隨機路徑，逐月模擬 70–95 歲的現金流；每條路徑的租金水準、每年空租月數、
              租金與通膨成長率、養生村月費成長率、醫療費用、失能照護起始年齡都不同。
            - 隨機程度（**示範假設**，無資料支持）：租金水準 ±{MC_NOISE['rent_level_sd'] * 100:.0f}%、
              租金成長率 ±{MC_NOISE['rent_growth_sd'] * 100:.0f} 個百分點、
              醫療費用 ±{MC_NOISE['medical_sd'] * 100:.0f}%（右尾較厚）、
              失能起始年齡 ±{MC_NOISE['care_age_sd']:.0f} 歲。
            - 「撐到 95 歲的機率」指備用金在 95 歲前不出現缺口的比例，**不是活到該年齡的機率**。
            - 租金、月費、勞保年金、醫療等基準值仍是示範假設，見「假設總表」；
              機率是這些假設加上隨機波動後的結果，不是預測。
            - 保證金依各園區公開資料，並假設不退還；實際退還條件依契約。
            - 使用固定隨機種子，所以同樣輸入每次結果一致。
            """
        )

    st.caption(
        "永豐信託費用依 2026 年活動條款試算（累積期 0.15%、給付期 0.2%，每月最低 500 元），"
        "實際條件以銀行公告為準。"
    )


# ============================================================
# 使用者旅程：一個示範人物從 55 歲到 95 歲怎麼使用本方案
# ============================================================
with tab_journey:

    # ---- 首頁橫幅（文字集中在這裡，方便修改）----
    HERO_EN = "YOUR HOME, YOUR FUTURE"
    HERO_LINES = ["從現在開始，", "為未來的自己", "創造更多可能。"]
    HERO_DESC = (
        "整合留房養老信託與退休預評，讓科技在簽約前看見缺口、簽約後持續把關。<br>"
        "讓每一份努力，都成為未來安心生活的底氣。"
    )
    HERO_PILLARS = [
        ("01", "看見缺口", "簽約前先算清楚，退休撐不撐得住"),
        ("02", "租金自動付", "租金進信託，月費自動支付"),
        ("03", "持續把關", "備用金不足前，提早預警"),
    ]

    pillars_html = "".join(
        f"<div class='hero-pi'><div class='n'>{n}</div><div class='t'>{t}</div><div class='s'>{sub}</div></div>"
        for n, t, sub in HERO_PILLARS
    )

    st.markdown("<div class='scope-front'></div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='hero'>"
        f"<div class='hero-en'>{HERO_EN}</div>"
        "<div class='hero-h'>"
        f"{HERO_LINES[0]}<br>{HERO_LINES[1]}<br><span class='acc'>{HERO_LINES[2]}</span>"
        "</div>"
        "<div class='hero-rule'></div>"
        f"<p class='hero-d'>{HERO_DESC}</p>"
        f"<div class='hero-p'>{pillars_html}</div>"
        "</div>",
        unsafe_allow_html=True
    )

    section_head(
        "FLOW", "一、模型流程與金流運作",
        "客戶端（Model A）與銀行端（Model B）共用同一條備用金曲線，"
        "下圖說明從客群篩選、累積期、入住到長期風險控管的金流運作。",
        lead_gap="2rem",
    )

    if not show_asset_image(
        "flow_diagram.png",
        caption=(
            "圖中數字為示範假設下的試算結果，銀行端採逐年成長路徑"
            "（第 1 年 200 戶、第 2–5 年 300→500 戶、第 6 年起 600 戶／年），"
            "與「Model B」分頁預設的「成長路徑（流程圖）」情境相同。"
        )
    ):
        st.info("找不到流程圖檔案（assets/flow_diagram.png）。")

    section_head(
        "JOURNEY", "二、使用者旅程｜陳阿姨的 40 年",
        "以一位示範人物為例，說明客戶從「有念頭」到「長期陪伴」每個階段做什麼、擔心什麼、"
        "系統與科技在哪裡幫上忙，以及永豐在哪個階段、以什麼方式收費。"
    )

    # ---- 示範人物（輸入固定，結果由模型即時計算）----
    JP = dict(age=55, rent=32000.0, savings_wan=500, pension=19200.0)
    JP_NOW = dict(fee=25000.0, dca=10000.0)     # 一開始的想法
    JP_ADJ = dict(fee=22000.0, dca=15000.0)     # 看過預評後的調整

    def jp_plan(fee, dca):
        yrs = MOVE_IN_AGE - JP["age"]
        pre = yrs if price_basis_current else 0
        bal = float(dca_balance(dca, dca_return, yrs, acc_fee_rate, acc_min_fee))
        reserve0 = JP["savings_wan"] * 10000 + bal
        kw = resolve_a_kwargs({
            **a_base,
            "rent_monthly": JP["rent"],
            "sc_monthly_fee": float(fee),
            "include_pension": True,
            "pension_monthly": JP["pension"],
        }, pre)
        mc = run_mc(float(round(reserve0)), tuple(sorted(kw.items())))
        det = simulate_retirement(current_reserve=reserve0, **kw)
        return reserve0, mc, det

    jp_r0_now, jp_mc_now, jp_det_now = jp_plan(**JP_NOW)
    jp_r0_adj, jp_mc_adj, jp_det_adj = jp_plan(**JP_ADJ)

    def jp_light(p):
        return "🟢" if p >= 0.8 else ("🟡" if p >= 0.5 else "🔴")

    p_now = jp_mc_now["success"]
    p_adj = jp_mc_adj["success"]

    DONE, PLAN_TAG = "✅ ", "🔲 "

    stages = [
        "55 歲｜有了念頭",
        "55 歲｜做預評",
        "55 歲｜調整並簽約",
        "56–69 歲｜累積期",
        "70 歲｜入住",
        "70–95 歲｜長期陪伴",
    ]

    lanes = [
        ("客戶在做什麼", [
            "在銀行 App 或理專推播看到「退休住得起養生村嗎？」",
            "輸入租金、存款、月存、勞保年金等 6 項資料",
            "依預評結果換成較低月費的園區、提高每月定期定額，簽約",
            "每月自動定期定額；每年收到預評更新",
            "搬進養生村；舊屋交包租代管業者出租",
            "月費自動支付；備用金不足前收到預警，及早調整",
        ]),
        ("客戶的擔心", [
            "「錢都在房子裡，現金不夠」",
            "「我到底夠不夠？」",
            "「會不會被綁住？」→ 簽約費 0 元、備而不用",
            "「錢有在累積嗎？」",
            "「舊房子沒人管怎麼辦？」",
            "「錢夠用到最後嗎？」",
        ]),
        ("系統與科技", [
            PLAN_TAG + "資料分析找出 55–65 歲有房客群",
            DONE + "預評引擎：機率模擬、園區配對、補救建議",
            PLAN_TAG + "電子簽約與身分驗證；" + DONE + "調整前後即時比較",
            DONE + "預評可隨時重算；" + PLAN_TAG + "API 取得最新租金行情",
            PLAN_TAG + "Open Banking／API 串接業者與信託專戶，租金自動撥付月費",
            PLAN_TAG + "OCR／GenAI 單據對帳＋人工抽檢；" + DONE + "備用金不足預警",
        ]),
        ("永豐得到什麼", [
            "潛在客戶（不收費）",
            "客戶資料與信任（不收費）",
            f"簽約費 {trust_setup_fee * (1 - setup_fee_discount):,.0f} 元（55 歲以上優惠）；開立信託專戶",
            f"累積期管理費 {acc_fee_rate * 100:.2f}%（每月最低 {acc_min_fee:,.0f} 元）＋豐存股手續費",
            f"給付期管理費 {trust_mgmt_fee_rate * 100:.1f}%（每月最低 {trust_min_fee:,.0f} 元）；業者轉介（待洽談）",
            "長期信託資產（AUM）與客戶留存",
        ]),
        ("合作夥伴", [
            "—",
            "養生村公開價位資料",
            "—",
            "—",
            "包租代管業者、養生村",
            "養生村（單據來源）、包租代管業者",
        ]),
    ]

    stage_colors = ["#3B5B92", "#3B5B92", "#3B5B92", "#4C7A5A", "#B06A2C", "#7A4C8A"]

    css = (
        "<style>"
        ".jm-wrap{overflow-x:auto;margin:0.5rem 0 1rem 0;}"
        ".jm-grid{display:grid;grid-template-columns:96px repeat(6,minmax(150px,1fr));gap:6px;min-width:1000px;}"
        ".jm-h{color:#fff;font-weight:700;padding:10px 8px;border-radius:8px;text-align:center;font-size:0.9rem;}"
        ".jm-l{font-weight:700;padding:10px 6px;font-size:0.85rem;display:flex;align-items:center;}"
        ".jm-c{background:rgba(128,128,128,0.12);border-radius:8px;padding:10px 8px;font-size:0.82rem;line-height:1.45;}"
        ".jm-c.tech{background:rgba(59,91,146,0.16);}"
        ".jm-c.bank{background:rgba(76,122,90,0.18);}"
        "</style>"
    )

    cells = ["<div class='jm-h' style='background:transparent'></div>"]
    for name, color in zip(stages, stage_colors):
        cells.append(f"<div class='jm-h' style='background:{color}'>{name}</div>")

    lane_class = {"系統與科技": "tech", "永豐得到什麼": "bank"}
    for lane_name, row in lanes:
        cells.append(f"<div class='jm-l'>{lane_name}</div>")
        for text in row:
            cells.append(f"<div class='jm-c {lane_class.get(lane_name, '')}'>{text}</div>")

    html = css + "<div class='jm-wrap'><div class='jm-grid'>" + "".join(cells) + "</div></div>"
    if not show_asset_image("journey_map.jpg"):
        st.markdown(html, unsafe_allow_html=True)

    st.caption(
        "✅ 本 app 已用試算實作　🔲 規劃中，尚未實作。"
        "合作夥伴的分潤與轉介條件尚待洽談；收費條款為永豐 2026 年活動條款，實際以銀行公告為準。"
    )

    # ---- 示範人物的數字（由模型即時計算）----
    section_head("PERSONA", "陳阿姨的數字")
    st.write(
        f"{JP['age']} 歲，舊屋預估月租 {JP['rent']:,.0f} 元，存款 {JP['savings_wan']} 萬，"
        f"預估勞保年金 {JP['pension']:,.0f} 元／月。"
        f"一開始想住月費 {JP_NOW['fee']:,.0f} 元的園區、每月存 {JP_NOW['dca']:,.0f} 元；"
        f"看過預評後，改選月費 {JP_ADJ['fee']:,.0f} 元的園區、每月存 {JP_ADJ['dca']:,.0f} 元。"
    )

    j1, j2, j3 = st.columns(3)
    j1.metric(
        "一開始的規劃：撐到 95 歲",
        f"{jp_light(p_now)} {p_now * 100:.0f}%",
        help=f"{MOVE_IN_AGE} 歲入住備用金約 {jp_r0_now / 10000:,.0f} 萬元"
    )
    j2.metric(
        "調整後：撐到 95 歲",
        f"{jp_light(p_adj)} {p_adj * 100:.0f}%",
        delta=f"{(p_adj - p_now) * 100:+.0f} 個百分點",
        help=f"{MOVE_IN_AGE} 歲入住備用金約 {jp_r0_adj / 10000:,.0f} 萬元"
    )
    j3.metric(
        "調整後入住備用金",
        f"{jp_r0_adj / 10000:,.0f} 萬元",
        delta=f"{(jp_r0_adj - jp_r0_now) / 10000:+,.0f} 萬元"
    )

    # 備用金一生曲線（標準情境，不含隨機）
    def jp_curve(fee, dca):
        yrs = MOVE_IN_AGE - JP["age"]
        ages_pre = [JP["age"] + k for k in range(yrs + 1)]
        vals_pre = [
            JP["savings_wan"] * 10000
            + float(dca_balance(dca, dca_return, k, acc_fee_rate, acc_min_fee))
            for k in range(yrs + 1)
        ]
        _, _, det = jp_plan(fee, dca)
        return (
            ages_pre + list(det["age_axis"]),
            [v / 10000 for v in vals_pre] + list(det["reserve_fund"] / 10000),
        )

    xs_now, ys_now = jp_curve(**JP_NOW)
    xs_adj, ys_adj = jp_curve(**JP_ADJ)

    life = go.Figure()
    life.add_trace(go.Scatter(
        x=xs_now, y=ys_now, mode="lines", name="一開始的規劃", line=dict(width=3, color=BRAND_TAN)
    ))
    life.add_trace(go.Scatter(
        x=xs_adj, y=ys_adj, mode="lines", name="調整後", line=dict(width=3, color=BRAND_WINE)
    ))
    life.add_vline(x=MOVE_IN_AGE, line_dash="dot", line_color="#B5A99C")
    life.update_layout(
        title="備用金一生的變化（標準情境，不含隨機波動）",
        xaxis_title="年齡（70 歲入住）", yaxis_title="萬元",
        height=360, margin=dict(l=10, r=10, t=50, b=10),
        legend=dict(orientation="h", y=-0.25)
    )
    st.plotly_chart(life, use_container_width=True)

    st.caption(
        "陳阿姨是示範人物，輸入為假設值，結果由客戶預評同一套引擎計算。"
        "累積期假設其他存款不增值，只有定期定額累積資產依報酬率成長。"
    )


# ============================================================
# 系統架構：資料與金流如何串接（原型設計，非已上線系統）
# ============================================================
with tab_arch:

    st.header("系統功能架構")
    st.write(
        "下圖為方案的規劃架構。"
        "**實線為本 app 已用試算實作的部分**（預評引擎、財務試算），"
        "**虛線為規劃中、尚未實作的部分**（API 串接與單據辨識）。"
    )

    arch_dot = """
    digraph G {
      rankdir=LR;
      node [shape=box, style="rounded,filled", fontname="Helvetica", fillcolor="#EEF3FA", color="#3B5B92"];
      edge [color="#3B5B92"];

      client [label="客戶\\n(55–65 歲)"];
      pre [label="退休可行性預評引擎\\n(規則式試算：缺口年齡、\\n最低月存、月費上限)", fillcolor="#DDEBD5"];
      trust [label="永豐信託專戶\\n(累積期＋給付期)", fillcolor="#DDEBD5"];
      dca [label="豐存股\\n定期定額", fillcolor="#DDEBD5"];
      bankm [label="銀行端財務試算\\n(AUM、收入、NPV)", fillcolor="#DDEBD5"];

      api [label="Open Banking / API 中台\\n(規劃)", style="rounded,dashed,filled", fillcolor="#FFFFFF"];
      rent [label="租金行情與實價登錄\\n(規劃)", style="rounded,dashed,filled", fillcolor="#FFFFFF"];
      agent [label="包租代管業者\\n(規劃)", style="rounded,dashed,filled", fillcolor="#FFFFFF"];
      village [label="養生村／機構\\n(規劃)", style="rounded,dashed,filled", fillcolor="#FFFFFF"];
      ocr [label="OCR／GenAI 單據辨識\\n＋人工抽檢 (規劃)", style="rounded,dashed,filled", fillcolor="#FFFFFF"];

      client -> pre;
      client -> dca;
      dca -> trust;
      rent -> pre [style=dashed];
      pre -> trust;
      trust -> bankm;
      agent -> api [style=dashed, label="租金"];
      api -> trust [style=dashed];
      trust -> api [style=dashed, label="月費撥款"];
      api -> village [style=dashed];
      village -> ocr [style=dashed, label="單據"];
      ocr -> trust [style=dashed, label="核銷"];
    }
    """
    st.graphviz_chart(arch_dot, use_container_width=True)

    st.caption(
        "前瞻科技對應：預評引擎（資料分析，目前為規則式試算）、"
        "Open Banking／API（金流與資料串接，規劃）、"
        "OCR／GenAI（單據辨識與核銷，規劃）。"
    )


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
        f"累積期定期定額 {dca_at_move_in / 10000:,.0f} 萬元"
        f"－簽約費 {setup_fee_paid / 10000:,.1f} 萬元"
        f"，累積期管理費 {acc_fee_total / 10000:,.1f} 萬元已含在定期定額餘額內）"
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
        f"客戶支付給銀行的費用（皆已從信託專戶扣除）：簽約費 {setup_fee_paid / 10000:,.1f} 萬元、"
        f"累積期管理費 {acc_fee_total / 10000:,.1f} 萬元、"
        f"入住後管理費 {result_a['trust_fee'].sum() / 10000:,.1f} 萬元、"
        f"額外月服務費 {result_a['service_fee'].sum() / 10000:,.1f} 萬元。"
        "備用金用完後銀行不再收費。"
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
            "銀行信託費用": (
                result_a["trust_fee"][start:end].sum()
                + result_a["service_fee"][start:end].sum()
            ),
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
        ("醫療與失能", -1),
        ("銀行信託費用", -1)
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
            reserve=scenario.get("reserve"),
            include_pension=scenario["pension"],
            rent_drop_rate=scenario["rent_drop"],
            guarantee_enabled=scenario["guarantee"],
            **scenario.get("extra", {})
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
        "預設「成長路徑」即流程圖採用的簽約規模（第 1 年 200 戶、第 2–5 年由 300 戶爬升到 500 戶、第 6 年起 600 戶）；"
        "選「自訂情境」時，客戶成長隨左側「銀行端③」滑桿即時變動。"
    )

    acquisition_scenario = st.radio(
        "選擇主要財務預測情境",
        ["成長路徑（流程圖）", "保守情境", "基準情境", "樂觀情境", "自訂情境"],
        index=0,
        horizontal=True
    )

    use_ramp = acquisition_scenario == "成長路徑（流程圖）"
    if use_ramp:
        start_new, annual_add, drop_rate = 200, 600, 0.05
    elif acquisition_scenario == "保守情境":
        start_new, annual_add, drop_rate = 20, 100, 0.10
    elif acquisition_scenario == "樂觀情境":
        start_new, annual_add, drop_rate = 100, 400, 0.03
    elif acquisition_scenario == "自訂情境":
        start_new, annual_add, drop_rate = (
            custom_start_new, custom_annual_add, custom_drop_rate
        )
    else:
        start_new, annual_add, drop_rate = 50, 200, 0.05

    years = projection_years
    bank_kwargs = {**bank_kwargs, "ramp": use_ramp}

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
        + ("第 2–5 年爬升至 500 戶、第 6 年起 " if use_ramp else "之後每年簽約 ")
        + f"{annual_add:g} 戶、啟動率 {activation_rate * 100:.0f}%、"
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

    if final_customers > 0 and final_aum / final_customers > 10_000_000:
        st.warning(
            f"平均每位客戶 AUM 約 {final_aum / final_customers / 10000:,.0f} 萬元，"
            "明顯高於一般客群的資產水準，請檢查「其他存款」、「每月定期定額」等設定是否合理。"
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
        {
            **a_base,
            "trust_fee_rate": trust_mgmt_fee_rate,
            "trust_min_fee": trust_min_fee,
            "service_fee_monthly": service_fee_monthly
        },
        price_basis_current,
        upfront_fee=setup_fee_paid,
        acc_fee_rate=acc_fee_rate,
        acc_min_fee=acc_min_fee
    )[example_sign_age]

    life_ages = np.arange(
        example_sign_age, MODEL_END_AGE + 1e-9, 1 / 12
    )

    life_dca, life_pool, life_float, *_life_rest = customer_lifecycle(
        life_ages,
        life_ages - example_sign_age,
        example_curve,
        dca_monthly,
        dca_return,
        include_float,
        float_days,
        acc_fee_rate,
        acc_min_fee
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
        "累積期信託管理費",
        "包租代管轉介收入",
        "入住後月服務費",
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
            "豐存股手續費", "累積期信託管理費", "包租代管轉介收入",
            "入住後月服務費", "租金過水利差收入", "總收入", "年度固定成本",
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
        {"名稱": "成長路徑（流程圖）", "start_new": 200, "annual_add": 600, "drop_rate": 0.05, "ramp": True},
        {"名稱": "保守情境", "start_new": 20, "annual_add": 100, "drop_rate": 0.10},
        {"名稱": "基準情境", "start_new": 50, "annual_add": 200, "drop_rate": 0.05},
        {"名稱": "樂觀情境", "start_new": 100, "annual_add": 400, "drop_rate": 0.03},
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
            **{**bank_kwargs, "ramp": scenario.get("ramp", False)}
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

    # --- 壓力測試：累積期收費（本專案獲利最依賴的一項）---
    st.subheader("壓力測試｜累積期收費若被降低或取消")
    acc_fee_share = float(
        df_bank["累積期信託管理費"].sum() / df_bank["總收入"].sum()
    ) if df_bank["總收入"].sum() > 0 else 0.0
    st.write(
        f"目前情境下，累積期信託管理費占 {years} 年總收入的 **{acc_fee_share * 100:.0f}%**，"
        "是本專案銀行端收入最依賴的一項；但累積期帳戶餘額小，"
        "每月最低收費相對偏重，客戶不一定接受。下表檢視這項收費降低、取消或改由客戶留在證券戶時，銀行端結果如何變化。"
    )

    show_sensitivity(
        "累積期收費情境比較",
        "累積期收費",
        [
            (f"現行：{acc_fee_rate * 100:.2f}% ＋每月最低 {acc_min_fee:,.0f} 元", (acc_fee_rate, acc_min_fee)),
            ("0.15% 無最低收費", (0.0015, 0)),
            ("0.10% 無最低收費", (0.0010, 0)),
            ("0.05% 無最低收費", (0.0005, 0)),
            ("累積期不收費（資金留在證券戶，70 歲才轉入信託）", (0.0, 0)),
        ],
        lambda v: dict(acc_fee_rate=v[0], acc_min_fee=v[1], dca_fee_rate=0.0 if v[0] == 0 and v[1] == 0 else dca_fee_rate)
    )

    eff_balance = max(dca_monthly * 12, 1)
    st.caption(
        f"帳戶僅累積滿 1 年（約 {eff_balance:,.0f} 元）時，每月最低 {acc_min_fee:,.0f} 元"
        f"相當於年費率約 {acc_min_fee * 12 / eff_balance * 100:.1f}%；"
        "此收費條件與最低收費是否持續，須以永豐實際商品條件為準（2026 年活動期間至 2026/12/31）。"
        "最後一列代表累積期無銀行端收入的情境，豐存股屬證券子公司服務，其手續費亦不計入。"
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
    # 關鍵驅動因子：哪些參數最影響銀行 NPV
    # --------------------------------------------------------
    st.subheader("哪些參數最影響銀行 NPV")

    st.write(
        "每次只改變一個參數，其餘維持目前設定，看 NPV 比目前設定增加或減少多少。"
        "條形越長，代表這個假設越需要用真實資料驗證。"
    )

    current_npv = float(df_bank.iloc[-1]["折現後累積現金流"])

    driver_definitions = [
        ("專戶資金運用利差", "0%", "1%",
         dict(pool_spread=0.0), dict(pool_spread=0.01)),
        ("每年固定營運成本", "50 萬", "300 萬",
         dict(fixed_cost_annual=500000), dict(fixed_cost_annual=3000000)),
        ("每戶年服務成本", "500 元", "3,000 元",
         dict(service_cost_per_customer=500),
         dict(service_cost_per_customer=3000)),
        ("目標客群簽約年齡", "55–60 歲", "62–67 歲",
         dict(sign_age_min=55, sign_age_max=60),
         dict(sign_age_min=62, sign_age_max=67)),
        ("入住後月服務費", "0 元", "1,000 元",
         dict(service_fee_monthly=0), dict(service_fee_monthly=1000)),
        ("每位新簽約戶獲客成本", "2,000 元", "10,000 元",
         dict(acquisition_cost=2000), dict(acquisition_cost=10000)),
        ("信託年管理費率", "0.2%", "0.6%",
         dict(trust_mgmt_fee_rate=0.002), dict(trust_mgmt_fee_rate=0.006)),
        ("給付期每月最低收費", "0 元", "1,000 元",
         dict(trust_min_fee=0), dict(trust_min_fee=1000)),
        ("入住時其他存款", "80 萬", "320 萬",
         dict(other_savings=800000), dict(other_savings=3200000)),
        ("簽約後啟動率", "50%", "90%",
         dict(activation_rate=0.5), dict(activation_rate=0.9))
    ]

    def variant_npv(override):
        m, _, _ = build_bank_model(
            start_new=start_new,
            annual_add=annual_add,
            drop_rate=drop_rate,
            years=years,
            **{**bank_kwargs, **override}
        )
        return float(m.iloc[-1]["折現後累積現金流"])

    driver_rows = []

    for label, low_text, high_text, low_override, high_override in driver_definitions:
        low_delta = variant_npv(low_override) - current_npv
        high_delta = variant_npv(high_override) - current_npv

        driver_rows.append({
            "參數": label,
            "低值": low_text,
            "高值": high_text,
            "低值 NPV 變化（元）": low_delta,
            "高值 NPV 變化（元）": high_delta,
            "影響幅度": abs(high_delta - low_delta)
        })

    df_drivers = pd.DataFrame(driver_rows).sort_values(
        "影響幅度", ascending=True
    )

    fig_drivers = go.Figure()

    fig_drivers.add_trace(
        go.Bar(
            y=df_drivers["參數"] + "（" + df_drivers["低值"] + "）",
            x=df_drivers["低值 NPV 變化（元）"],
            orientation="h",
            name="低值情境"
        )
    )

    fig_drivers.add_trace(
        go.Bar(
            y=df_drivers["參數"] + "（" + df_drivers["高值"] + "）",
            x=df_drivers["高值 NPV 變化（元）"],
            orientation="h",
            name="高值情境"
        )
    )

    fig_drivers.update_layout(
        title=f"相對目前設定的 NPV 變化（目前 NPV：{money_auto(current_npv)}）",
        xaxis_title="NPV 變化（元）",
        height=520,
        barmode="relative"
    )

    st.plotly_chart(fig_drivers, use_container_width=True)

    st.caption(
        "條形越長的參數，對結論的影響越大。"
        "專戶利差涉及法規，固定成本與服務成本須由銀行內部提供，簽約年齡與存款水準須由客群調查驗證。"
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
             lambda v: f"{v * 100:.2f}%"),
            ("入住後月服務費", "service_fee_monthly", 0.0, 10000.0,
             lambda v: f"{v:,.0f} 元／月")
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
            "搜尋上限：管理費率 5%、啟動率 100%、簽約費 10 萬元、存款利差 3%、月服務費 1 萬元、簽約規模 200 倍。"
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
              豐存股手續費、累積期信託管理費、包租代管轉介收入（入住後）、
              入住後月服務費、租金過水利差。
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
        "下表列出模型使用的主要參數、目前設定值與來源類別。"
    )

    PLAN = "企劃書給定"
    PUBLIC = "公開資料（待核實）"
    OFFICIAL = "官方公開資料（已查證）"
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
        # ---- 市場參考 ----
        ("市場", "全國安養信託累計受益人數", "22.76 萬人", OFFICIAL, "金管會，經濟日報 2026/9/1 報導，截至 2026 年 6 月底；30 家業者"),
        ("市場", "全國安養信託受益人數年成長", "16.87%", OFFICIAL, "同上；推算全國一年新增約 3.3 萬人"),
        ("市場", "全國安養信託信託財產本金", "約 2,075 億元", OFFICIAL, "同上，年增約 3 成；平均每位受益人約 91 萬元（計算值）"),
        ("客戶預評", "機率模擬路徑數", f"{N_MC:,} 條（固定隨機種子）", DEMO, "僅用於呈現結果的區間，不是預測"),
        ("客戶預評", "租金水準波動", f"±{MC_NOISE['rent_level_sd'] * 100:.0f}%", DEMO, "無資料支持；平均不變的對數常態"),
        ("客戶預評", "租金／通膨／月費成長率波動", f"±{MC_NOISE['rent_growth_sd'] * 100:.0f}／{MC_NOISE['inflation_sd'] * 100:.1f}／{MC_NOISE['sc_growth_sd'] * 100:.0f} 個百分點", DEMO, "每條路徑固定一個偏差"),
        ("客戶預評", "醫療費用波動", f"±{MC_NOISE['medical_sd'] * 100:.0f}%（右尾較厚）", DEMO, "平均不變的對數常態"),
        ("客戶預評", "失能照護起始年齡波動", f"±{MC_NOISE['care_age_sd']:.0f} 歲", DEMO, "以失能照護起始年齡為中心"),
        ("客戶預評", "每年空租月數", f"平均 {vacancy_months} 個月（卜瓦松分布）", DEMO, "沿用空租月份設定"),
        ("客戶預評", "養生村參考價位與保證金", "8 間園區", PUBLIC, "TVBS 健康 2026/7 整理的公開資料；實際以園區公告與契約為準；保證金假設不退還"),
        ("客戶預評", "紅黃綠燈門檻", "≥80% 綠、50–80% 黃、<50% 紅", DEMO, "示範設定"),
        ("市場", "永豐占全國安養信託比重", "3%–5%", DEMO, "推估值，非永豐實際數字；對應全行一年新增約 1,000–1,600 人"),
        ("市場", "本專案每年簽約戶數占全行新增量", f"約 {annual_add / 1600 * 100:.0f}%–{annual_add / 1000 * 100:.0f}%", DEMO, "目前設定的每年簽約戶數 ÷ 上列全行年新增量推估範圍"),
        # ---- Model B ----
        ("B", "初始專案投入", f"{initial_investment / 10000:,.0f} 萬元", PLAN, "企劃書預算"),
        ("B", "目標客群簽約年齡", f"{sign_age_min}–{sign_age_max} 歲", PLAN, "企劃書：55–65 歲有房預備退休族"),
        ("B", "開發期分攤年數", f"{dev_years} 年", DEMO, "預算支出時程未提供"),
        ("B", "折現率", f"{discount_rate * 100:.1f}%", DEMO, "應採銀行內部資金成本"),
        ("B", "簽約後啟動率", f"{activation_rate * 100:.0f}%", DEMO, "零成本預開戶的休眠比例未知"),
        ("B", "每年新增簽約戶數", (f"第 1 年 {start_new:g}、第 2–5 年爬升至 {annual_add * 5 / 6:g}、第 6 年起 {annual_add:g}" if use_ramp else f"第 1 年 {start_new:g}、之後 {annual_add:g}"), DEMO, "待通路與試辦資料；可對照上列市場參考"),
        ("B", "啟動戶年流失率", f"{drop_rate * 100:.1f}%", DEMO, "待試辦資料"),
        ("B", "信託簽約費", f"{trust_setup_fee:,.0f} 元（優惠 {setup_fee_discount * 100:.0f}%）", OFFICIAL, "永豐安養信託官網「信福啟航」2026 優惠：55 歲以上 0 元，至 2026/12/31，銀行保留變更權利"),
        ("B", "給付期信託年管理費率", f"{trust_mgmt_fee_rate * 100:.2f}%", OFFICIAL, "同上：財產給付期年費率 0.2%"),
        ("B", "給付期每月最低收費", f"{trust_min_fee:,.0f} 元", OFFICIAL, "同上：每月最低收 500 元"),
        ("B", "累積期信託年管理費率", f"{acc_fee_rate * 100:.2f}%", OFFICIAL, "同上：存款＋理財商品 0.15%；純存款 0%（模型未納入純存款方案）"),
        ("B", "累積期每月最低收費", f"{acc_min_fee:,.0f} 元", OFFICIAL, "同上：存款＋理財商品每月最低收 500 元"),
        ("B", "備用金池存款利差", f"{pool_spread * 100:.2f}%", DEMO, "預設 0，需資金成本資料"),
        ("B", "包租代管轉介年收入", f"{agent_referral_fee:,.0f} 元／戶", DEMO, "企劃列為收入類型，金額未提供"),
        ("B", "入住後月服務費", f"{service_fee_monthly:,.0f} 元／月", DEMO, "企劃書未列此項，預設 0；由客戶專戶負擔，備用金用完即停止收取"),
        ("B", "豐存股手續費率", f"{dca_fee_rate * 100:.2f}%", DEMO, "待商品條件"),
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
        ["全部", PLAN, OFFICIAL, PUBLIC, DEMO],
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
        "所有示範假設都可以在左側調整。"
    )
