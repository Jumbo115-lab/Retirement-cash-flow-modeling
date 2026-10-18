"""不需 Plotly/Streamlit 的命令列示範：四情境比較、Monte Carlo、敏感度，並輸出 CSV 到 outputs/。

用法：python run_demo.py [--n 2000] [--reserve 3000000]
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from retirement_sim import Params, SCENARIOS, compare_scenarios, monte_carlo, sensitivity, required_reserve

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000, help="Monte Carlo 路徑數")
    ap.add_argument("--reserve", type=float, default=None, help="入住日退休備用金（元）")
    ap.add_argument("--input", type=str, default=None, help="參數 JSON（見 data/sample_input.json）")
    ap.add_argument("--out", type=str, default="outputs")
    a = ap.parse_args()

    base = Params.from_dict(json.load(open(a.input, encoding="utf-8"))) if a.input else Params()
    if a.reserve is not None:
        base = base.with_overrides(initial_reserve=a.reserve)
    out = Path(a.out); out.mkdir(exist_ok=True)

    print(f"\n基準參數：入住 {base.move_in_age} 歲、模擬至 {base.end_age} 歲、備用金 {base.initial_reserve:,.0f} 元")
    print("（租金 32,000／月費 25,000 為提案示範值，非已驗證行情）\n")

    tbl, dfs = compare_scenarios(base)
    print("== 四情境（確定性）比較 ==")
    print(tbl.drop(columns="key").round(0).to_string(index=False))
    tbl.to_csv(out / "scenario_comparison.csv", index=False, encoding="utf-8-sig")
    for k, df in dfs.items():
        df.to_csv(out / f"monthly_{k}.csv", index=False, encoding="utf-8-sig")

    print("\n== Monte Carlo（假設情境模擬，非真實機率預測）==")
    rows = []
    for k, sc in SCENARIOS.items():
        s = monte_carlo(sc.build(base), n=a.n)["summary"]
        rows.append(dict(情境=sc.name, **{x: v for x, v in s.items() if x not in ("note", "n_paths")}))
    mc = pd.DataFrame(rows)
    print(mc.round(3).to_string(index=False))
    mc.to_csv(out / "monte_carlo_summary.csv", index=False, encoding="utf-8-sig")

    print("\n== 敏感度（基準情境，影響『撐到終點所需備用金』）==")
    sens = sensitivity(base)
    print(sens.drop(columns="name").round(3).to_string(index=False))
    sens.to_csv(out / "sensitivity.csv", index=False, encoding="utf-8-sig")

    print("\n== 範例問題：租金 32,000、月費 25,000、每年空租 2 個月、修繕增加、月費逐年成長 ==")
    q = base.with_overrides(rent_monthly=32_000, facility_monthly=25_000,
                            vacancy_months_per_year=2, repair_monthly=2_500)
    for age in (90, 95):
        print(f"  撐到 {age} 歲所需備用金（確定性）：{required_reserve(q, age):,.0f} 元")
    print(f"\n輸出檔已寫入 {out.resolve()}")


if __name__ == "__main__":
    main()
