"""參數定義：所有假設都集中在這裡，且每個參數都標示資料類型。

資料類型（source_type）：
- public_reference   公開資料參考值：應由官方資料查詢後填入（程式內數值僅為占位示範）
- user_input         使用者輸入值：客戶個人狀況（備用金、其他收入、入住年齡…）
- scenario_assumption 情境假設值：無可靠公開數據，需合作機構/業者資料驗證

重要：金額一律為「入住日（move_in_age）當時的名目新台幣」，
之後每年依各自成長率逐年調整（年初調價，不是逐月複利）。
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields, replace, asdict
from typing import Any

PUBLIC = "public_reference"
USER = "user_input"
ASSUMPTION = "scenario_assumption"

SOURCE_LABELS = {
    PUBLIC: "公開資料參考值",
    USER: "使用者輸入值",
    ASSUMPTION: "情境假設值",
}


@dataclass(frozen=True)
class Params:
    # ---- 基本資料 ----
    assess_age: int = 60            # 開始評估年齡（僅供說明，不進入現金流）
    move_in_age: int = 70           # 出租舊屋並入住養生村的年齡（模擬起點）
    end_age: int = 95               # 模擬終止年齡
    initial_reserve: float = 3_000_000   # 入住日當天可動用的退休備用金（現金/存款，不含房屋市值）
    other_income_monthly: float = 15_000  # 勞保年金/退休金等每月其他收入
    other_income_growth: float = 0.0      # 其他收入年調整率（年金通常固定，預設 0）

    # ---- 房屋租金與成本 ----
    rent_monthly: float = 32_000    # 入住日每月租金（提案示範值，非已驗證行情）
    rent_growth: float = 0.01       # 年租金成長率（可為負）
    vacancy_months_per_year: float = 1.0   # 平均每年空租月數
    mgmt_fee_rate: float = 0.10     # 包租代管費率（占實收租金）
    repair_monthly: float = 1_500   # 每月修繕預留金
    major_repair_cost: float = 300_000   # 大修一次費用（入住日幣值）
    major_repair_interval_years: float = 10  # 平均每幾年一次大修；0 = 不考慮
    tax_insurance_monthly: float = 2_500  # 房屋稅、地價稅、保險費（月平均）
    guarantee_enabled: bool = False  # 租金保證（可選情境，非銀行已確定承諾）
    guarantee_payout_ratio: float = 0.85  # 保證時每月實付租金占市場租金比例（忽略空租）

    # ---- 退休支出 ----
    facility_monthly: float = 25_000     # 養生村每月基本費用（提案示範值）
    facility_growth: float = 0.025       # 養生村費用年成長率
    deposit: float = 500_000             # 入住押金（保守視為不可動用/不退還）
    other_one_time: float = 100_000      # 搬遷、家具等一次性支出
    care_monthly: float = 10_000         # 額外照護費（自 care_start_age 起）
    care_start_age: int = 80
    care_growth: float = 0.03            # 照護費年成長率
    living_monthly: float = 8_000        # 個人生活費
    inflation: float = 0.015             # 一般生活費通膨率（稅費、生活費、修繕、醫療）
    medical_monthly_extra: float = 2_000  # 額外醫療支出（月）
    medical_shock_annual_prob: float = 0.05   # 年度重大醫療事件機率
    medical_shock_cost: float = 150_000       # 單次重大醫療自付費用

    # ---- 信託費用（兩種計價方式擇一，避免重複收費）----
    trust_fee_mode: str = "fixed"        # "fixed" 固定月費 或 "rate" 依備用金餘額計費
    trust_fee_fixed_monthly: float = 300
    trust_fee_rate_annual: float = 0.001  # 年費率，按月計於「月初信託專戶餘額」
    trust_signup_fee: float = 10_000     # 一次性簽約費（若適用）

    # ---- Monte Carlo 假設分布（皆為假設，不是歷史估計）----
    mc_rent_growth_sd: float = 0.02
    mc_facility_growth_sd: float = 0.01
    mc_care_growth_sd: float = 0.015
    mc_inflation_sd: float = 0.01
    mc_repair_cv: float = 0.5            # 大修/醫療事件費用的變異係數（lognormal）

    def months(self) -> int:
        return int(round((self.end_age - self.move_in_age) * 12))

    def years(self) -> int:
        return int(-(-self.months() // 12))

    def with_overrides(self, **kw: Any) -> "Params":
        return replace(self, **kw)

    def validate(self) -> None:
        if self.end_age <= self.move_in_age:
            raise ValueError("end_age 必須大於 move_in_age")
        if self.trust_fee_mode not in ("fixed", "rate"):
            raise ValueError("trust_fee_mode 只能是 'fixed' 或 'rate'")
        if not 0 <= self.vacancy_months_per_year <= 12:
            raise ValueError("vacancy_months_per_year 需介於 0–12")
        if not 0 <= self.mgmt_fee_rate < 1:
            raise ValueError("mgmt_fee_rate 需介於 0–1")
        if self.initial_reserve < 0:
            raise ValueError("initial_reserve 不可為負")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Params":
        names = {f.name for f in fields(cls)}
        unknown = set(d) - names
        if unknown:
            raise ValueError(f"未知參數：{sorted(unknown)}")
        return cls(**d)


# ------------------------------------------------------------------
# 參數說明表（UI 與 data_sources.csv 共用）
# (欄位, 中文名稱, 單位, 資料類型, 說明/來源)
# ------------------------------------------------------------------
PARAM_META: list[tuple[str, str, str, str, str]] = [
    ("assess_age", "開始評估年齡", "歲", USER, "僅供說明"),
    ("move_in_age", "入住/出租年齡", "歲", USER, "可由客戶調整"),
    ("end_age", "模擬終止年齡", "歲", USER, "預設 95"),
    ("initial_reserve", "入住日退休備用金", "元", USER, "現金/存款；不含房屋市值"),
    ("other_income_monthly", "每月其他退休收入", "元/月", PUBLIC, "勞保老年年金：用勞保局試算（本專案附公式實作）；其他收入由客戶輸入"),
    ("other_income_growth", "其他收入年調整率", "%/年", USER, "年金依法調整條件複雜，預設 0（保守）"),
    ("rent_monthly", "每月租金", "元/月", PUBLIC, "內政部租金查詢系統（特定契約樣本，僅作參考，非成交保證）"),
    ("rent_growth", "年租金成長率", "%/年", PUBLIC, "主計總處 CPI 房租類指數可作參考，但不應假設與總指數同步"),
    ("vacancy_months_per_year", "每年空租月數", "月/年", ASSUMPTION, "無公開數據；待合作包租代管業者資料驗證"),
    ("mgmt_fee_rate", "包租代管費率", "占實收租金", ASSUMPTION, "待合作業者報價確認"),
    ("repair_monthly", "每月修繕預留金", "元/月", ASSUMPTION, "待合作業者資料驗證"),
    ("major_repair_cost", "大修單次費用", "元", ASSUMPTION, "待驗證"),
    ("major_repair_interval_years", "平均大修間隔", "年", ASSUMPTION, "待驗證；0 = 不考慮"),
    ("tax_insurance_monthly", "房屋稅費及保險費", "元/月", USER, "依客戶房屋實際稅單與保單"),
    ("guarantee_enabled", "租金保證情境", "是/否", ASSUMPTION, "僅為可選情境，非銀行已確定承諾"),
    ("guarantee_payout_ratio", "保證實付租金比例", "比例", ASSUMPTION, "假設"),
    ("facility_monthly", "養生村每月基本費用", "元/月", ASSUMPTION, "提案示範值 25,000，尚待合作機構官方價目確認"),
    ("facility_growth", "養生村費用年成長率", "%/年", ASSUMPTION, "待機構調價歷史驗證"),
    ("deposit", "入住押金", "元", ASSUMPTION, "保守視為不可動用；實際退還條件待確認"),
    ("other_one_time", "其他一次性支出", "元", USER, "搬遷、家具等"),
    ("care_monthly", "額外照護費", "元/月", ASSUMPTION, "待機構照護升級價目確認"),
    ("care_start_age", "照護費開始年齡", "歲", ASSUMPTION, "情境假設"),
    ("care_growth", "照護費年成長率", "%/年", ASSUMPTION, "待驗證"),
    ("living_monthly", "個人生活費", "元/月", USER, "客戶輸入"),
    ("inflation", "一般生活費通膨率", "%/年", PUBLIC, "主計總處 CPI 總指數可作參考"),
    ("medical_monthly_extra", "額外醫療支出", "元/月", ASSUMPTION, "情境假設"),
    ("medical_shock_annual_prob", "年度重大醫療事件機率", "機率", ASSUMPTION, "假設；確定性模型以期望值攤入"),
    ("medical_shock_cost", "重大醫療事件費用", "元", ASSUMPTION, "假設"),
    ("trust_fee_mode", "信託計價方式", "fixed/rate", ASSUMPTION, "兩者擇一，避免重複收費；待永豐實際費率"),
    ("trust_fee_fixed_monthly", "信託固定月費", "元/月", ASSUMPTION, "待永豐實際收費確認"),
    ("trust_fee_rate_annual", "信託管理年費率", "%/年", ASSUMPTION, "待永豐實際收費確認"),
    ("trust_signup_fee", "信託簽約費", "元", ASSUMPTION, "待永豐實際收費確認"),
    ("mc_rent_growth_sd", "MC：租金成長率標準差", "%", ASSUMPTION, "假設分布，非歷史估計"),
    ("mc_facility_growth_sd", "MC：養生村費用成長率標準差", "%", ASSUMPTION, "假設分布"),
    ("mc_care_growth_sd", "MC：照護費成長率標準差", "%", ASSUMPTION, "假設分布"),
    ("mc_inflation_sd", "MC：通膨率標準差", "%", ASSUMPTION, "假設分布"),
    ("mc_repair_cv", "MC：事件費用變異係數", "比例", ASSUMPTION, "假設分布"),
]

PARAM_SOURCE = {name: st for name, _, _, st, _ in PARAM_META}
PARAM_LABEL = {name: label for name, label, _, _, _ in PARAM_META}


# ------------------------------------------------------------------
# 四種情境（皆為情境假設，並附設定理由）
# ------------------------------------------------------------------
@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    rationale: str
    overrides: dict = field(default_factory=dict)

    def build(self, base: Params) -> Params:
        return base.with_overrides(**self.overrides)


SCENARIOS: dict[str, Scenario] = {
    "base": Scenario("base", "A 基準情境",
        "使用提案示範值（租金 32,000／月費 25,000）與溫和假設，作為比較起點；並非已驗證的市場行情。", {}),
    "optimistic": Scenario("optimistic", "B 樂觀情境",
        "租金較高且成長較快、空租少、修繕少、費用成長較低、照護需求較輕。",
        dict(rent_monthly=35_000, rent_growth=0.02, vacancy_months_per_year=0.5,
             repair_monthly=1_000, major_repair_interval_years=15,
             facility_growth=0.02, care_growth=0.025, care_monthly=8_000,
             inflation=0.012, medical_monthly_extra=1_000)),
    "stress": Scenario("stress", "C 壓力情境",
        "租金下修且不成長、每年空租 2 個月、修繕與大修增加、機構費用與照護費成長加快、通膨較高。",
        dict(rent_monthly=28_000, rent_growth=0.0, vacancy_months_per_year=2.0,
             mgmt_fee_rate=0.12, repair_monthly=2_500, major_repair_cost=400_000,
             major_repair_interval_years=7, facility_growth=0.035, care_growth=0.04,
             inflation=0.025, medical_monthly_extra=3_000)),
    "extreme": Scenario("extreme", "D 極端壓力情境",
        "同時出現租金下跌、長空租期（每年 3.5 個月）、高額修繕、提早且昂貴的照護及高費用成長；用來測試失敗邊界。",
        dict(rent_monthly=26_000, rent_growth=-0.005, vacancy_months_per_year=3.5,
             mgmt_fee_rate=0.12, repair_monthly=3_500, major_repair_cost=600_000,
             major_repair_interval_years=5, facility_growth=0.045,
             care_monthly=20_000, care_start_age=78, care_growth=0.05,
             inflation=0.03, medical_monthly_extra=6_000)),
}


# ------------------------------------------------------------------
# 勞保老年年金試算（公式取自勞保局「老年年金給付」簡易試算頁，2026-10-17 讀取）
# 以較有利者發給；展延每年 +4%（最多 +20%）；提前每年 -4%（最多提前 5 年）。
# 結果僅供參考，實際金額以勞保局核定為準。
# ------------------------------------------------------------------
def bli_old_age_annuity(avg_insured_salary: float, insured_years: float,
                        claim_age_offset_years: float = 0.0) -> float:
    """claim_age_offset_years：相對法定請領年齡，正=展延、負=提前（-5～+5）。"""
    if insured_years < 15:
        raise ValueError("保險年資需滿 15 年以上才可請領老年年金")
    if not -5 <= claim_age_offset_years <= 5:
        raise ValueError("展延/提前年數需介於 -5～+5")
    adj = 1 + 0.04 * claim_age_offset_years
    f1 = (avg_insured_salary * insured_years * 0.00775 + 3000) * adj
    f2 = avg_insured_salary * insured_years * 0.0155 * adj
    return max(f1, f2)
