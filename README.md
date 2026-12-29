# 個人化學習分析與智慧讀書規劃系統（Personal Learning Analytics System）

以 Python 實作的**完整挑戰版本**個人化學習分析與智慧讀書規劃系統，支援 **CLI 指令列** 與 **Streamlit 網頁儀表板** 雙介面，結合 `pandas` 資料聚合、`matplotlib` 五種視覺化圖表、外部 CSV 匯入、簡單線性回歸分數趨勢預測與自動化讀書排程追蹤。

所有資料皆以 **JSON 格式**儲存在與程式目錄 `src/` 同級的 `data/` 資料夾中。

---

## 專案目錄結構

```text
Programming Python/
├── src/                        # 程式執行與模組目錄
│   ├── __init__.py
│   ├── config.py               # 路徑、預設使用者設定與驗證常數（指向同級 data/）
│   ├── validator.py            # 學習紀錄欄位驗證規則
│   ├── storage.py              # JSON 讀寫、原子存檔、使用者設定與外部 CSV 匯入
│   ├── records.py              # 新增、查詢/篩選、修改、刪除學習紀錄
│   ├── analytics.py            # pandas 統計分析、效率分數、複習優先級、線性回歸分數預測
│   ├── planner.py              # 讀書計畫條件驗證、自動排程演算法與完成率追蹤
│   ├── charts.py               # 5 種 matplotlib 圖表（並支援純 Python SVG 備援）
│   ├── main.py                 # 完整版 CLI 互動主程式（選單 1–13, 0）
│   └── app.py                  # Streamlit 互動式網頁儀表板
├── data/                       # 與 src/ 同級的資料儲存目錄
│   ├── study_records.json      # 學習紀錄 JSON（預附 5 筆範例資料）
│   ├── study_plans.json        # 讀書計畫與完成追蹤 JSON（產生計畫後自動建立）
│   ├── user_settings.json      # 使用者規劃偏好設定 JSON（自動儲存）
│   ├── sample_import.csv       # 外部 CSV 匯入範例檔
│   └── charts/                 # 匯出的 PNG / SVG 圖表檔案
├── tests/
│   └── test_system.py          # 完整自動化單元測試
└── README.md
```

---

## 環境需求與安裝

- **Python 3.10+**（已於 Python 3.14 驗證通過）
- 套件需求：`pandas`、`matplotlib`、`streamlit`

```powershell
python -m pip install pandas matplotlib streamlit
```

---

## 快速開始

### 1. 啟動 Streamlit 網頁介面（推薦展示用）

```powershell
python -m streamlit run src/app.py
```

### 2. 啟動 CLI 指令列介面

於專案根目錄執行（或進入 `src/` 執行 `python main.py`，皆會自動定位至同級的 `data/`）：

```powershell
python src/main.py
```

### 3. 執行自動化測試

```powershell
python -m unittest discover -s tests -v
```

---

## 完整功能清單

### Level 1：核心資料管理與驗證
- **新增 / 檢視 / 修改 / 刪除學習紀錄**：支援依日期排序、科目/主題篩選、最近 7 天、指定日期區間；修改後重新驗證並更新 `updated_at`；刪除前需二次確認。
- **嚴格輸入驗證**：檢查日期格式（`YYYY-MM-DD`）、科目/主題不可空白、學習分鐘數（`1`–`1440`）、測驗分數（可留白或 `0`–`100`）、專注程度（`1`–`5`）、主題難度（`1`–`5`）、備註長度上限（`300` 字）。
- **JSON 儲存與外部 CSV 匯入**：採暫存檔原子寫入避免資料損毀；匯入 CSV 時支援 UTF-8 / UTF-8-BOM / Big5 編碼、欄位檢查與逐列驗證（內附 `data/sample_import.csv` 可直接測試）。

### Level 2：統計分析（pandas）與效率指標
- **整體學習摘要**：總時間、平均每次時間、學習天數、平均分數（無測驗時顯示提示而非 `0`）、平均專注/難度、最常學習科目與主題。
- **科目分析 & 主題分析**：以 `subject - topic` 唯一識別主題，計算**學習效率分數**（缺少測驗分數時採用策略 B：`0.6 * F + 0.4 * (100 - D)`）。
- **四項複習規則判定**：綜合低分、高難度少練習、低專注與超過 7 天未複習，標記「需要優先複習」、「建議安排複習」或「目前維持良好」。

### Level 3：智慧建議、讀書規劃與進階分析
- **複習優先級排序與四類個人化建議**：分數建議、時間建議、專注建議與複習建議。
- **自動讀書計畫（`planner.py`）**：依複習優先級、平均分數、難度與間隔天數自動排程，遵守每日可用時間、單次學習上限、休息時間、可讀書星期，並避免同日重複排入相同主題。
- **計畫完成追蹤**：支援更新每筆計畫狀態（`pending` / `completed` / `skipped`）、實際學習時間與心得，自動計算 `completion_rate`。
- **簡單分數趨勢預測**：以最小平方法線性回歸分析歷次測驗分數，輸出趨勢斜率、決定係數 $R^2$ 與下次測驗分數預測值（限制在 `0`–`100`）。
- **五種 `matplotlib` 視覺化圖表**：
  1. 每日學習時間趨勢（折線圖）
  2. 各科目總學習時間（長條圖）
  3. 測驗分數與專注程度（散佈圖，附註僅呈現關聯性）
  4. 主題複習優先級排行（水平長條圖）
  5. 測驗分數趨勢與線性回歸預測（折線 + 回歸線 + 預測點）
