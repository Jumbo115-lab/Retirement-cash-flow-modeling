# 模擬 A：退休現金流壓力測試

回答的問題：**在什麼條件下「留房養老」可行？在什麼條件下客戶會出現退休資金缺口？**
不是證明方案成功，而是找出可行條件與失敗條件。

## 快速開始
```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v      # 測試（25 項）
python run_demo.py                           # 命令列示範，輸出到 outputs/（只需 numpy/pandas）
python -m streamlit run app.py               # 互動式 Dashboard
```
`run_demo.py` 可用 `--input data/sample_input.json --reserve 5000000 --n 5000`。

## 專案結構
| 檔案 | 內容 |
|---|---|
| `retirement_sim/params.py` | 所有參數、資料類型標示、四情境與理由、勞保年金公式 |
| `retirement_sim/model.py` | 逐月現金流引擎（向量化） |
| `retirement_sim/analysis.py` | 必要備用金、情境比較、Monte Carlo、敏感度 |
| `retirement_sim/plots.py` | Plotly 圖表 |
| `app.py` | Streamlit Dashboard |
| `data_sources.csv` | 每個參數的類型、來源、限制，及來源存取紀錄 |
| `data/sample_input.json` | 範例輸入 |
| `tests/test_model.py` | 現金流、備用金扣減、耗盡邏輯測試 |
| `MODEL_LIMITATIONS.md` | 模型限制 |

## 公式（月為單位；金額為入住日名目幣值，每年年初調整）
```
實收租金   = 租金 × (1+租金成長)^年 × 出租率      （租金保證情境：× 保證比例、忽略空租）
可用現金流 = 實收租金 − 包租代管費 − 修繕與房屋支出 − 信託費
             − 養生村費用 − 照護/生活/醫療 + 其他退休收入 − 一次性支出(僅首月)
備用金_m   = max(0, 備用金_{m-1} + 可用現金流_m)
資金缺口_m = max(0, −(備用金_{m-1} + 可用現金流_m))
```
- 房屋市值與未實現增值**不**進入任何公式。
- 信託費兩種計價擇一：固定月費，或按月初信託專戶餘額 × 年費率 ÷ 12。
- 事件區分：首次負現金流 ≠ 備用金開始動用 ≠ 備用金耗盡 ≠ 累積缺口。
- 累積缺口 = 備用金不足時「未能支付的金額」加總，之後的盈餘不沖銷缺口。
- 「必要備用金」= 使整段期間缺口為 0 的最小入住日備用金（固定月費有封閉解，費率計價用二分法）。
- 沒有耗盡就顯示「模擬期間內未耗盡」，不硬給年齡。

## 資料類型
Dashboard 與 `data_sources.csv` 把參數分成：
🟦 公開資料參考值（租金、通膨、年金）／🟩 使用者輸入值／🟧 情境假設值（空租、代管費、修繕、機構月費…）。
**程式內的數值只是占位示範，不是已驗證數據。** 租金 32,000、月費 25,000 來自提案示範。

## 如何改成真實基準
1. 內政部租金查詢：查縣市/行政區/型態/屋齡，記錄日期，填入 `rent_monthly`。
2. 主計總處 CPI：下載總指數與房租類指數，算年增率，填入 `inflation`、`rent_growth`。
3. 勞保年金：用勞保局試算（或 Dashboard 側邊欄的公式實作）填入 `other_income_monthly`。
4. 養生村價目、代管費率、空租、修繕：向合作機構詢價；在取得前維持假設並做敏感度分析。

## Monte Carlo
租金/月費/照護費/通膨年成長率 ~ Normal（平均＝情境設定、標準差見 `mc_*`）；
每年空租月數 ~ Binomial(12, 平均空租月數/12)；大修與重大醫療事件為每年 Bernoulli × Lognormal 費用。
這些分布都是**假設**，結果稱為「假設情境模擬」，不是真實機率預測。
