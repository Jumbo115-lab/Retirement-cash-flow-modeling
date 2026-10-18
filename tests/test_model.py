"""核心邏輯測試（標準庫 unittest，可用 `python -m unittest` 或 pytest 執行）。
所有案例都用簡單數字，可手算驗證。"""
import unittest
import numpy as np

from retirement_sim import Params, simulate_deterministic, required_reserve, monte_carlo, bli_old_age_annuity
from retirement_sim.analysis import required_reserve_from_components
from retirement_sim.model import build_components, deterministic_shocks

# 「乾淨」參數：所有雜項歸零，只剩租金、月費、其他收入
CLEAN = dict(
    move_in_age=70, end_age=72,            # 24 個月
    initial_reserve=100_000, other_income_monthly=0, other_income_growth=0,
    rent_monthly=10_000, rent_growth=0, vacancy_months_per_year=0, mgmt_fee_rate=0,
    repair_monthly=0, major_repair_cost=0, major_repair_interval_years=0, tax_insurance_monthly=0,
    guarantee_enabled=False,
    facility_monthly=15_000, facility_growth=0, deposit=0, other_one_time=0,
    care_monthly=0, care_growth=0, living_monthly=0, inflation=0,
    medical_monthly_extra=0, medical_shock_annual_prob=0, medical_shock_cost=0,
    trust_fee_mode="fixed", trust_fee_fixed_monthly=0, trust_fee_rate_annual=0, trust_signup_fee=0,
)


def P(**kw):
    return Params(**{**CLEAN, **kw})


class TestCashflow(unittest.TestCase):
    def test_monthly_net_is_rent_minus_facility(self):
        df, s = simulate_deterministic(P())
        self.assertEqual(len(df), 24)
        self.assertTrue(np.allclose(df["net_cashflow"], -5_000))

    def test_full_formula_hand_calc(self):
        # 租金 30,000，空租 0，代管費 10% → 實收 27,000
        # 修繕 1,000、稅保 2,000、信託固定 500、月費 20,000、生活 5,000、其他收入 8,000
        p = P(rent_monthly=30_000, mgmt_fee_rate=0.10, repair_monthly=1_000, tax_insurance_monthly=2_000,
              trust_fee_fixed_monthly=500, facility_monthly=20_000, living_monthly=5_000,
              other_income_monthly=8_000)
        df, _ = simulate_deterministic(p)
        expected = 27_000 - 1_000 - 2_000 - 500 - 20_000 - 5_000 + 8_000   # = 6,500
        self.assertAlmostEqual(df["net_cashflow"].iloc[5], expected)

    def test_vacancy_reduces_rent(self):
        df, _ = simulate_deterministic(P(vacancy_months_per_year=2))
        self.assertAlmostEqual(df["rent_collected"].iloc[0], 10_000 * (1 - 2 / 12))

    def test_one_time_costs_only_first_month(self):
        df, _ = simulate_deterministic(P(deposit=50_000, other_one_time=10_000, trust_signup_fee=5_000))
        self.assertAlmostEqual(df["one_time"].iloc[0], 65_000)
        self.assertEqual(df["one_time"].iloc[1:].sum(), 0)
        self.assertAlmostEqual(df["net_cashflow"].iloc[0], -5_000 - 65_000)

    def test_annual_step_growth(self):
        df, _ = simulate_deterministic(P(facility_growth=0.10, end_age=73))
        self.assertAlmostEqual(df["facility"].iloc[11], 15_000)          # 第 1 年仍是原價
        self.assertAlmostEqual(df["facility"].iloc[12], 16_500)          # 第 2 年起 +10%
        self.assertAlmostEqual(df["facility"].iloc[24], 18_150)

    def test_care_starts_at_age(self):
        df, _ = simulate_deterministic(P(care_monthly=7_000, care_start_age=71, end_age=73))
        self.assertEqual(df["care"].iloc[11], 0)
        self.assertEqual(df["care"].iloc[12], 7_000)

    def test_guarantee_ignores_vacancy(self):
        df, _ = simulate_deterministic(P(guarantee_enabled=True, guarantee_payout_ratio=0.8,
                                         vacancy_months_per_year=6))
        self.assertAlmostEqual(df["rent_collected"].iloc[0], 8_000)


class TestReserve(unittest.TestCase):
    def test_reserve_drawdown(self):
        df, _ = simulate_deterministic(P())
        self.assertAlmostEqual(df["reserve_balance"].iloc[0], 95_000)
        self.assertAlmostEqual(df["reserve_balance"].iloc[9], 50_000)
        self.assertTrue(df["reserve_in_use"].iloc[:20].all())       # 前 20 個月都在動用備用金
        self.assertFalse(df["reserve_in_use"].iloc[20:].any())      # 用完後無備用金可動用，改記缺口

    def test_depletion_exact_month_and_shortfall(self):
        # 備用金 100,000、每月 −5,000 → 第 20 個月（index 19）剛好用完，不算缺口；index 20 開始缺口
        df, s = simulate_deterministic(P())
        self.assertAlmostEqual(df["reserve_balance"].iloc[19], 0)
        self.assertEqual(df["shortfall"].iloc[:20].sum(), 0)
        self.assertAlmostEqual(df["shortfall"].iloc[20], 5_000)
        self.assertAlmostEqual(s["cumulative_shortfall"], 4 * 5_000)       # index 20–23 共 4 個月
        self.assertAlmostEqual(s["depletion_age"], 70 + 20 / 12)
        self.assertTrue((df["reserve_balance"] >= 0).all())

    def test_balance_never_negative_when_far_underfunded(self):
        df, _ = simulate_deterministic(P(initial_reserve=0))
        self.assertTrue((df["reserve_balance"] >= 0).all())
        self.assertAlmostEqual(df["shortfall"].sum(), 24 * 5_000)

    def test_not_depleted_label(self):
        df, s = simulate_deterministic(P(initial_reserve=1_000_000))
        self.assertIsNone(s["depletion_age"])
        self.assertEqual(s["depletion_label"], "模擬期間內未耗盡")
        self.assertEqual(s["cumulative_shortfall"], 0)

    def test_surplus_never_draws_reserve(self):
        df, s = simulate_deterministic(P(rent_monthly=20_000))              # 每月 +5,000
        self.assertFalse(df["reserve_in_use"].any())
        self.assertFalse(df["cashflow_negative"].any())
        self.assertIsNone(s["first_negative_cashflow_age"])
        self.assertAlmostEqual(df["reserve_balance"].iloc[-1], 100_000 + 24 * 5_000)

    def test_flags_distinguish_events(self):
        # 前 12 個月租金高（現金流為正），之後租金歸零 → 負現金流開始時間 ≠ 備用金耗盡時間
        p = P(rent_monthly=20_000, initial_reserve=10_000, end_age=74)
        df, s = simulate_deterministic(p)
        self.assertIsNone(s["first_negative_cashflow_age"])  # 租金固定 20,000 > 15,000
        p2 = P(rent_monthly=10_000, initial_reserve=10_000, end_age=72)
        df2, s2 = simulate_deterministic(p2)
        self.assertEqual(s2["first_negative_cashflow_age"], 70.0)
        self.assertEqual(s2["reserve_first_used_age"], 70.0)
        self.assertAlmostEqual(s2["depletion_age"], 70 + 2 / 12)            # 10,000 / 5,000 → index 2 缺口


class TestRequiredReserve(unittest.TestCase):
    def test_required_reserve_closed_form(self):
        # 每月 −5,000 共 24 個月 → 需要 120,000
        self.assertAlmostEqual(required_reserve(P()), 120_000)

    def test_required_reserve_makes_shortfall_zero(self):
        p = P(rent_monthly=12_000, facility_growth=0.05, end_age=75)
        need = required_reserve(p)
        df, s = simulate_deterministic(p, reserve0=need + 1)
        self.assertEqual(s["cumulative_shortfall"], 0)
        df2, s2 = simulate_deterministic(p, reserve0=max(need - 1_000, 0))
        self.assertGreater(s2["cumulative_shortfall"], 0)

    def test_rate_mode_bisection_consistent(self):
        p = P(trust_fee_mode="rate", trust_fee_rate_annual=0.012, end_age=73)
        need = required_reserve(p)
        _, ok = simulate_deterministic(p, reserve0=need + 1)
        _, bad = simulate_deterministic(p, reserve0=max(need - 500, 0))
        self.assertEqual(ok["cumulative_shortfall"], 0)
        self.assertGreater(bad["cumulative_shortfall"], 0)

    def test_required_reserve_zero_when_surplus(self):
        self.assertEqual(required_reserve(P(rent_monthly=20_000)), 0)

    def test_target_age_override(self):
        p = P(end_age=75)
        self.assertAlmostEqual(required_reserve(p, 71), 12 * 5_000)


class TestMonteCarlo(unittest.TestCase):
    def test_zero_uncertainty_matches_deterministic(self):
        p = P(rent_growth=0.01, facility_growth=0.02, end_age=75, initial_reserve=0)
        _, s = simulate_deterministic(p)
        mc = monte_carlo(p.with_overrides(mc_rent_growth_sd=0, mc_facility_growth_sd=0,
                                          mc_care_growth_sd=0, mc_inflation_sd=0), n=50, seed=1)
        self.assertAlmostEqual(mc["cumulative_shortfall"].mean(), s["cumulative_shortfall"], places=4)

    def test_reproducible_with_seed(self):
        p = Params()
        a = monte_carlo(p, n=200, seed=7)["summary"]
        b = monte_carlo(p, n=200, seed=7)["summary"]
        self.assertEqual(a, b)

    def test_balance_nonnegative_and_prob_range(self):
        mc = monte_carlo(Params(), n=300, seed=3)
        self.assertTrue((mc["balance"] >= 0).all())
        self.assertTrue(0 <= mc["summary"]["prob_depleted_by_end"] <= 1)

    def test_vacancy_mean(self):
        from retirement_sim.analysis import _vacancy_occupancy
        p = Params(vacancy_months_per_year=2.0)
        occ = _vacancy_occupancy(p, 4000, np.random.default_rng(0))
        self.assertAlmostEqual((1 - occ.mean()) * 12, 2.0, delta=0.1)


class TestBLI(unittest.TestCase):
    def test_formula_takes_better_of_two(self):
        # 投保薪資 45,800、年資 30：第一式 45,800*30*0.775%+3,000=13,649.5；第二式 45,800*30*1.55%=21,297 → 取第二式
        self.assertAlmostEqual(bli_old_age_annuity(45_800, 30), 45_800 * 30 * 0.0155)

    def test_defer_and_early(self):
        base = bli_old_age_annuity(40_000, 20)
        self.assertAlmostEqual(bli_old_age_annuity(40_000, 20, 5), base * 1.20)
        self.assertAlmostEqual(bli_old_age_annuity(40_000, 20, -5), base * 0.80)

    def test_min_years(self):
        with self.assertRaises(ValueError):
            bli_old_age_annuity(40_000, 10)


if __name__ == "__main__":
    unittest.main()
