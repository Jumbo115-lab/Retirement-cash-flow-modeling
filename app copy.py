import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

# 設定網頁標題與配置
st.set_page_config(page_title="永豐全齡安心生態圈 - 商業競賽模擬 Dashboard", layout="wide")

st.title("🏛️ 永豐全齡安心生態圈 — 雙端商業可行性模擬 Dashboard")
st.caption("本系統整合【模擬 A：客戶端退休現金流壓力測試】與【模擬 B：銀行端商業損益與損益兩平分析】")

# ==========================================
# 側邊欄：統一參數設定（預設帶入台北市真實數據基準）
# ==========================================
st.sidebar.header("📍 核心參數設定（台北市基準）")

import sys
sys.path.insert(0, ".")

from retirement_sim import Params

# ===== 1. 官方租金資料：目前找到的是「全國」，不是台北市 =====
# =========================
# 租金基準：台北市
# =========================

RENT_MONTHLY = 14_859  # 台北市租金基準，元/月

# 全國整戶（層）租金分位數：比較用，不代表台北市分位數
NATIONAL_RENT_Q25 = 10_000
NATIONAL_RENT_Q50 = 15_000
NATIONAL_RENT_Q75 = 20_000
NATIONAL_RENT_CONTRACTS = 249_346

RENT_DATA_AREA = "台北市"
RENT_DATA_TYPE = "整戶（層）"



# ===== 2. CPI：請填入你從官方資料算出的年增率 =====
# 請使用小數格式：1.5% = 0.015
# 以下兩個數字先填你算好的結果，不要直接照抄示範值
INFLATION_RATE = 2.73%   # CPI 總指數年增率，例如 0.015
RENT_GROWTH_RATE = 1.73% # CPI 房租類指數年增率，例如 0.020

# 確認已填入實際計算結果，避免把空值當成真實資料
if INFLATION_RATE is None or RENT_GROWTH_RATE is None:
    print("租金資料已設定，但請先填入 CPI 總指數與房租類指數的實際年增率。")
else:
    base = Params(
        rent_monthly=RENT_MONTHLY,
        inflation=INFLATION_RATE,
        rent_growth=RENT_GROWTH_RATE
    )
    print("已建立更新後的模型參數：")
    print("租金基準：", base.rent_monthly)
    print("一般通膨率：", base.inflation)
    print("租金成長率：", base.rent_growth)

# 客戶端參數
st.sidebar.subheader("👤 客戶端 (留房養老)")
rent_monthly = st.sidebar.number_input("每月租金行情 (元/月)", value=38000, step=1000)
rent_growth = st.sidebar.slider("租金年成長率 (%)", 0.0, 5.0, 2.4, 0.1) / 100
sc_monthly_fee = st.sidebar.number_input("養生村基本月費 (元/月)", value=35000, step=1000)
sc_growth = st.sidebar.slider("養生村費年成長率 (%)", 0.0, 5.0, 3.0, 0.1) / 100
inflation = st.sidebar.slider("核心通膨率 (%)", 0.0, 5.0, 2.0, 0.1) / 100
current_reserve = st.sidebar.number_input("入住日初始備用金 (萬元)", value=300, step=50) * 10000



# 銀行端參數
st.sidebar.subheader("🏦 銀行端 (商業損益)")
initial_investment = st.sidebar.number_input("銀行初始投入成本 (萬元)", value=1850, step=50) * 10000
trust_setup_fee = st.sidebar.number_input("每戶信託開戶費 (元/一次性)", value=5000, step=500)
trust_mgmt_fee_rate = st.sidebar.slider("信託年管理費率 (%)", 0.1, 2.0, 0.5, 0.1) / 100
agent_referral_fee = st.sidebar.number_input("每戶包租代管轉介年收入 (元/年)", value=2000, step=500)
fixed_cost_annual = st.sidebar.number_input("銀行每年固定營運成本 (萬元)", value=150, step=10) * 10000

# ==========================================
# 頁籤分類：切換客戶端與銀行端
# ==========================================
tab1, tab2 = st.tabs(["👥 模擬 A：客戶端壓力測試", "🏢 模擬 B：銀行端損益兩平"])

# ------------------------------------------
# TAB 1: 模擬 A (客戶端) 簡化核心邏輯渲染
# ------------------------------------------
with tab1:
    st.header("客戶端退休現金流壓力測試")
    st.write("模擬一位 **70 歲**入住養生村、預期活到 **95 歲**（共 300 個月）的長者，在不同情境下的資金壽命。")
    
    # 建立 300 個月的時間軸
    months = 300
    age_axis = np.linspace(70, 95, months)
    
    # 簡單向量化模擬引擎 (對齊交接說明的月營運公式)
    net_cash_flow = np.zeros(months)
    reserve_fund = np.zeros(months)
    shortfall = np.zeros(months)
    
    current_res = current_reserve
    for m in range(months):
        year = m // 12
        # 階梯式逐年調整金額
        r_in = rent_monthly * ((1 + rent_growth) ** year) * (11/12) # 扣除預估空租
        mgmt_fee = r_in * 0.10
        sc_out = sc_monthly_fee * ((1 + sc_growth) ** year)
        living_out = 15000 * ((1 + inflation) ** year) # 基本生活費假設
        
        # 月可用現金流
        m_flow = r_in - mgmt_fee - sc_out - living_out + 19200 # 加上勞保年金 19200
        net_cash_flow[m] = m_flow
        
        # 備用金水位動態扣減
        if m == 0:
            reserve_fund[m] = max(0, current_res + m_flow)
        else:
            reserve_fund[m] = max(0, reserve_fund[m-1] + m_flow)
            
        if (reserve_fund[m-1] if m > 0 else current_res) + m_flow < 0:
            shortfall[m] = -((reserve_fund[m-1] if m > 0 else current_res) + m_flow)

    # 尋找資金耗盡年齡
    exhaust_idx = np.where(reserve_fund == 0)[0]
    exhaust_age_text = f"🚨 資金將於 **{age_axis[exhaust_idx[0]]:.1f} 歲** 耗盡" if len(exhaust_idx) > 0 else "✅ 備用金在模擬期間內未耗盡！"
    
    # 指標看板
    col1, col2, col3 = st.columns(3)
    col1.metric("資金安全狀態", exhaust_age_text)
    col2.metric("累積資金缺口", f"${shortfall.sum():,.0f} 元")
    col3.metric("撐到95歲所需必要備用金", f"${max(0, shortfall.sum()):,.0f} 元" if shortfall.sum() > 0 else "$0 元")

    # 繪製 Plotly 線圖
    fig_a = go.Figure()
    fig_a.add_trace(go.Scatter(x=age_axis, y=reserve_fund, mode='lines', name='備用金餘額水位', line=dict(color='rgb(31, 119, 180)', width=3)))
    fig_a.update_layout(title="🧠 退休信託專戶備用金預測曲線 (70歲 -> 95歲)", xaxis_title="年齡 (歲)", yaxis_title="備用金餘額 (元)", height=450)
    st.plotly_chart(fig_a, use_container_width=True)

# ------------------------------------------
# TAB 2: 模擬 B (銀行端) 嚴謹損益邏輯
# ------------------------------------------
with tab2:
    st.header("永豐銀行端損益與初期投資回收分析")
    st.write(f"評估回收競賽設定的 **${initial_investment/10000:,.0f} 萬元** 初始系統研發與行銷投入。")
    
    sc_type = st.radio("選擇銀行獲客成長情境：", ["保守 (年增10戶)", "基準 (年增30戶)", "樂觀 (年增60戶)"], horizontal=True)
    
    # 決定獲客動態
    if "保守" in sc_type:
        start_new, annual_add, drop_rate = 5, 10, 0.10
    elif "樂觀" in sc_type:
        start_new, annual_add, drop_rate = 20, 60, 0.03
    else:
        start_new, annual_add, drop_rate = 10, 30, 0.05
        
    years = 10
    df_bank = pd.DataFrame(index=range(1, years + 1))
    
    cust_prev = 0
    list_active, list_new = [], []
    for y in range(1, years + 1):
        new_c = start_new if y == 1 else annual_add
        lost_c = int(np.round(cust_prev * drop_rate))
        end_c = cust_prev + new_c - lost_c
        list_active.append(end_c)
        list_new.append(new_c)
        cust_prev = end_c
        
    df_bank['新進客戶數'] = list_new
    df_bank['年底客戶數'] = list_active
    # 計算交接說明嚴格要求的：平均有效客戶數
    df_bank['平均有效客戶數'] = (df_bank['年底客戶數'] + df_bank['年底客戶數'].shift(1).fillna(0)) / 2
    
    # 銀行真實收入計算 (信託帳戶平均規模假設 500 萬)
    avg_asset = 5000000
    df_bank['信託簽約費'] = df_bank['新進客戶數'] * trust_setup_fee
    df_bank['信託管理費'] = df_bank['平均有效客戶數'] * avg_asset * trust_mgmt_fee_rate
    df_bank['代管轉介佣金'] = df_bank['平均有效客戶數'] * agent_referral_fee
    df_bank['總收入'] = df_bank['信託簽約費'] + df_bank['信託管理費'] + df_bank['代管轉介佣金']
    df_bank['固定成本'] = fixed_cost_annual
    df_bank['年度淨損益'] = df_bank['總收入'] - df_bank['固定成本']
    df_bank['累積現金流'] = df_bank['年度淨損益'].cumsum() - initial_investment
    
    # 尋找回收年限
    be_year = "超過 10 年"
    for idx, row in df_bank.iterrows():
        if row['累積現金流'] >= 0:
            be_year = f"第 {idx} 年"
            break
            
    # 看板
    b1, b2, b3 = st.columns(3)
    b1.metric("第 10 年總客戶規模", f"{df_bank.iloc[-1]['年底客戶數']:.0f} 戶")
    b2.metric("第 5 年年度營運損益", f"${df_bank.loc[5, '年度淨損益']/10000:,.1f} 萬元")
    b3.metric("🎯 1,850萬預估回本時間", be_year, delta="營運兩平" if "第" in be_year else "尚未回本")
    
    # 繪製累積現金流回收曲線
    fig_b = go.Figure()
    fig_b.add_trace(go.Bar(x=df_bank.index, y=df_bank['年度淨損益'], name='當年度淨損益', marker_color='lightgreen'))
    fig_b.add_trace(go.Scatter(x=df_bank.index, y=df_bank['累積現金流'], mode='lines+markers', name='累積投資現金流', line=dict(color='red', width=3)))
    fig_b.add_shape(type="line", xmin=1, xmax=10, ymin=0, ymax=0, line=dict(color="gray", dash="dash"))
    fig_b.update_layout(title="💰 永豐銀行 10 年財務回收進度與損益兩平預測", xaxis_title="專案年度", yaxis_title="新台幣金額 (元)", height=450)
    st.plotly_chart(fig_b, use_container_width=True)
    
    # 呈現嚴謹數據表格
    st.subheader("📋 銀行端 10 年預測財務報表 (經平均有效戶數修正)")
    st.dataframe(df_bank[['新進客戶數', '年底客戶數', '平均有效客戶數', '總收入', '年度淨損益', '累積現金流']].style.format("{:,.0f}"))
