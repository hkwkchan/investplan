```text
retirement-agent/
├── pyproject.toml              # uv 專案設定與依賴管理
├── data/
│   └── benchmarks.parquet      # 內建公開歷史基準數據 (Shiller + FRED CPI/T-Bill)
├── src/
│   ├── plan/                   # [層 1] 純確定性金融引擎 (零 LLM 依賴)
│   │   ├── schemas.py          # Pydantic v2 嚴格輸入/輸出模型
│   │   ├── data_provider.py    # 靜態基準 / 參數化 / 自訂 CSV 介面
│   │   ├── dca.py              # 定期定額、單筆投入、通膨調整與費用率拖累
│   │   ├── withdrawal.py      # 提領引擎 (固定比例、動態護欄、優先提領債券策略)
│   │   └── simulator.py        # 歷史滾動回測與蒙地卡羅模擬 (NumPy 向量化)
│   ├── mcp_server/             # [層 2] MCP Server 封裝
│   │   └── server.py           # FastMCP 暴露 plan 工具給外部 AI 客戶端
│   ├── agent/                  # [層 3] LangGraph 狀態機
│   │   ├── state.py            # TypedDict 定義對話、已收集參數與模擬結果
│   │   ├── graph.py            # StateGraph 節點與條件邊路由
│   │   └── llm.py              # 支援 Ollama / Gemini / OpenAI 自由切換
│   └── ui/                     # [層 4] 互動介面
│       └── app.py              # Streamlit/Chainlit + Plotly 互動圖表
├── tests/
│   ├── test_engine_math.py     # 數學精準度、帳務守恆與邊界條件單元測試
│   └── test_agent_routing.py   # 自然語言參數抽取與工具呼叫測試
└── Dockerfile
```

## Tier 1：核心必備（沒做會像玩具計算機）

這三個模組能把理想化的複利公式，變成貼近真實市場的模擬工具。

### 再平衡策略（Rebalancing）

有了股債比就必須處理比例漂移問題。建議支援四種模式：

- **不再平衡（Buy & Hold Drift）**：任由股票成長導致權重自然漂移。
- **定期再平衡（Calendar）**：每年、每季或每月強制調回目標比例。
- **門檻再平衡（Threshold / Band）**：例如股債比偏離超過 ±5%
  才觸發買賣。
- **現金流再平衡（Cashflow Rebalancing）**：實務上最受歡迎——不賣出既有部位，
  而是將每期新的 DCA 資金優先買入低於目標比例的資產，大幅降低交易摩擦。

### 通膨與成本拖累（Inflation & Fee/Tax Drag）

- **名目 vs. 實質購買力**：所有結果同時回傳名目金額與扣除通膨後的
  「今日購買力」。
- **費用與稅務參數**：支援輸入年度總費用率（Expense Ratio）與簡易稅率選項
  （例如股息預扣稅或資本利得稅），讓使用者直觀看到 0.03%
  （低費率指數 ETF）與 1.5%（高費率基金）在 20 年後的複利差距。

### 風險與績效指標套件（Risk Metrics）

專業回測工具不只看「最後剩多少錢」，引擎應預設輸出以下結構化指標：

- **CAGR（年化複利報酬率）** 與 **總投入成本 vs. 淨獲利**。
- **最大回撤（Max Drawdown）** 與 **最差年份報酬**（用來衡量心理承受度）。
- **風險調整報酬**：波動率（標準差）、夏普比率（Sharpe Ratio）
  與專看下行風險的索提諾比率（Sortino Ratio）。
- **滾動報酬（Rolling Returns）**：例如歷史上任意持有 5 年、10 年、20 年的勝率與最差年化報酬。

## Tier 2：高價值亮點（開源專案的差異化核心）

加入這些功能後，你的專案就能涵蓋投資的完整生命週期，
並真正發揮 AI Agent 的比較分析優勢。

### 提領期與順序報酬風險（Decumulation & Sequence Risk）

把「累積期（DCA）」無縫銜接到「退休提領期」，
支援對比不同提領邏輯：

- 固定金額（隨通膨調整）。
- 動態護欄（市場大跌時微調花費）。
- 優先提領債券（Bond-First / Bucket Strategy），
  測試退休初期就遇上股災時的資金存活率。

### 雙軌壓力測試（Monte Carlo + 歷史極端情境）

- **蒙地卡羅模擬**：輸出 P10（悲觀）、P50（中位數）、P90（樂觀）的資產區間
  與目標達成率；進階可採用區塊抽樣（Block Bootstrap）
  來保留市場連跌或高通膨的連續性。
- **歷史情境重演**：利用內建靜態基準數據，一鍵測試「如果剛好在 2000 年網路泡沫、
  2008 年金融海嘯或 2022 年股債雙殺前夕投入，會發生什麼事？」

### 多策略並列對比（Side-by-Side Comparison）

這個功能對對話式 AI 極為友善。設計一個 `compare_scenarios` 工具，
讓使用者一句話就能比較：

- 「單筆一次投入（Lump Sum）vs. 分 12 個月 DCA」
- 「80/20 vs. 60/40 vs. 100% 股票基準」

## Tier 3：進階擴充（V2 路線圖）

第一版可先預留 Schema 欄位，等核心跑順再補上：

- **動態現金流事件（Cashflow Events）**：例如每年 DCA 金額隨薪資成長 3%、
  第 5 年單筆領出頭期款，或退休後第 10 年開始多出一筆固定退休金 / 租金收入。
- **滑降路徑（Glide Path）**：隨時間自動調降風險，例如前 10 年維持 80/20，
  退休前 5 年每年自動轉移 4% 到債券。
- **基本 / 進階參數分層（Smart Defaults）**：將波動率、股債相關係數、通膨率設好合理預設值，
  平常隱藏在進階設定中，避免 Agent 每次對話都得反問使用者十幾個問題才能開始算。