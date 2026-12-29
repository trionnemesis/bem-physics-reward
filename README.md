# BEM Physics Reward

**繁體中文** · [English](README.en.md)

**裂縫往哪裡長？板上能開多大的孔？如果把求解器的答案當成獎勵，小型語言模型能學會選孔嗎？**

這裡有三個可以分開執行的 C++17 數值實驗。共同起點是二維線彈性破壞力學與邊界元素法（Boundary Element Method, BEM）。只有 `reward/` 使用小型語言模型（Small Language Model, SLM）。另外兩項以數值特徵訓練代理，分別處理選孔與裂縫逐步擴展。

[51 頁專題論文](growth/thesis/BEM_Path.pdf) · [破壞力學導讀](docs/fracture-mechanics.md) · [SLM 訓練導讀](docs/slm-training.md) · [研究重現與獨立審稿](docs/review.md) · [研究議題](https://github.com/trionnemesis/bem-physics-reward/issues)

[**▶ 觀看 2 分鐘研究短片｜減重 20%，還能承受原本 95% 的拉力嗎？**](https://www.youtube.com/watch?v=JfCDrUHuaWU) · 英語旁白，繁體中文字幕

<a href="https://www.youtube.com/watch?v=JfCDrUHuaWU"><img src="docs/bem-video-cover.png" width="560" alt="在 YouTube 觀看 BEM Physics Reward 短片，從開孔減重到追蹤鋸齒裂縫"></a>

| 從哪個問題開始 | 第一個指令 | 要觀察的輸出 |
|---|---|---|
| [裂縫擴展](growth/README.md) · 哪一步需要更細的網格？ | `make demo` | 16 步的方向、長度、加密決策和參考路徑差 |
| [SLM 後訓練](reward/README.md) · 物理獎勵能改變選孔策略嗎？ | `make slm` | 凍結 Qwen、物理獎勵、監督式訓練和近鄰的比較 |
| [選擇性加密](adaptive/README.md) · 哪些開孔方案需要細算？ | `make holes` | 代理是否選對孔徑、漏放多少不合格方案、用了幾次細算 |

## 先看同一個案例的兩種答案

一塊 200 × 400 mm 的等厚受拉板，中央座標為原點。水平裂縫中心在 (44, −66) mm，半長 16 mm。若在 (0, 100) mm 開圓孔，要求保留無孔板至少 95% 的**指定裂縫起裂載重**，最多能減重多少？

| 減重方案 | 直進準則保留率 | 允許首次偏轉的保留率 | 直進準則獎勵 |
|---|---:|---:|---:|
| A · 0% | 100.00% | 100.00% | 0 |
| B · 5% | 99.85% | 99.53% | 0.25 |
| C · 10% | 99.33% | **97.48%** | 0.50 |
| D · 15% | 97.96% | 92.70% | 0.75 |
| E · 20% | **95.15%** | 85.04% | 1.00 |

直進準則選 **E**，最大環向應力準則（MTS）選 **C**。物理獎勵模型這一題也選 C，但訓練使用直進準則，所以只拿到 0.50 分。這是[留出題 `44_66_16` 的細網格驗算](reward/report/example.txt)。改變破壞準則，最佳動作與學習目標就可能一起改變。

## 開始執行

```bash
git clone https://github.com/trionnemesis/bem-physics-reward.git
cd bem-physics-reward
python3 examples/read_cases.py
```

上面只讀取 CSV，用 Python 標準函式庫核對選孔、臨界加密與鋸齒路徑。要實際求解或訓練，在 Linux 或 Windows WSL2 安裝下列套件。建議使用 Python 3.10 以上。三項快速實驗都能只用 CPU 執行。

```bash
# Debian / Ubuntu
sudo apt-get update
sudo apt-get install -y git build-essential libopenblas-dev python3

# 從儲存庫根目錄選一項執行
make demo        # C++ 分別推進代理和全程細算路徑
make slm         # 使用快取特徵重訓輸出層
make holes       # 重訓選孔代理，重播 N96 與 N192 評分
make test        # 檔案校驗、數值複核、範例與三項快速測試
```

下載專案並裝好套件後，以上實驗都能離線執行，無需 API 金鑰。`make test` 使用已封存的批次答案。完整重算與下載原模型的選項見[重現指南](docs/review.md)。

## 破壞力學路線 · 追蹤鋸齒裂縫

代理每步用兩層低成本 BEM 解估計有號的 I、II 型應力強度因子。嶺迴歸修正尖端係數，回歸樹估計位移增量的誤差，決定是否加密。接著由 MTS 求方向、由 Paris 型成長律求長度。兩條路徑各自更新幾何，代理無法從參考路徑取回正確位置。

![附錄 C 的示範路徑。上圖為兩條裂尖軌跡，下圖為各步位置差。代理只在第 4 和第 6 步加密。](docs/assets/zigzag.png)

圖中 `Z-732903-0004A` 在第 4、6 步加密，最大位置差 **2.770 µm**。本條省下 87.50% 細算。圖中鋸齒來自剪力換向，沒有預先指定每一段的走向。

| 測試批次 | 路徑數 | 代理 H／全程 H | H 減少 | 路徑最大偏差 P95 |
|---|---:|---:|---:|---:|
| [主試驗](growth/report/eval/agent/summary.csv) | 384 | 309／6,144 | **94.97%** | 0.004986 mm |
| [固定模型另抽試片](growth/report/repeat/eval/agent/summary.csv) | 384 | 393／6,144 | **93.60%** | 0.005440 mm |
| [兩塊試片的反例](growth/report/small/eval/agent/summary.csv) | 6 | 24／96 | **75.00%** | 0.004699 mm |

### 細算次數和路徑偏差怎麼讀？

H 是主試驗採用的最細網格。每個批次先對單一路徑取 16 步中最大的同步尖端距離，再跨路徑取第 95 百分位。主試驗包含 128 塊試片，每塊各跑三種載重。70 條路徑個別未能省足 90%。代理每步仍解兩層粗網格，因此全層合計求解次數由 12,288 增至 12,906。部署時間從 661.62 秒降至 76.30 秒，減少 88.47%，另需一次性建模約 613.65 秒。

**哪些改善能歸功於學習？** 雙網格外推、僅學習修正、再加自適應細算的 P95 分別為 30.595、5.170、4.986 µm。大部分改善來自尖端修正。[配對重抽區間](growth/report/analysis/bootstrap.csv) 尚無法確認加密選時穩定優於等次數隨機排程。

若只關心起裂時的開孔判定，請看 [`adaptive/` 的直進測試](adaptive/report/eval/straight/summary.csv)。A 至 C 共 14,400 題與 N96 全量選孔一致，N96 求解由 72,000 次降至 386 次。另取接近門檻的 320 題改用 N192，卻有 [32 題改選](adaptive/report/dense/summary.csv)。參考網格也有離散誤差。

## SLM 路線 · 把求解結果變成五個動作的獎勵

`reward/` 凍結 **Qwen2.5-0.5B-Instruct**，在五個候選詞元的分數上訓練一個線性修正層，共 `5 × (896 + 1) = 4,485` 個參數。每個幾何都有五個動作的 BEM 結果。通過 95% 門檻時，獎勵為減重百分點除以 20，否則為 −1。主方法直接列舉這五個動作，最大化含熵項的單步期望獎勵。

| 同一批 480 題，N96 評分 | 平均獎勵 ↑ | 未達門檻 ↓ | 命中最佳方案 ↑ |
|---|---:|---:|---:|
| 凍結 Qwen | 0.1953 | 21 | 89 |
| 物理獎勵訓練 | 0.4745 | 20 | 226 |
| 同輸出層的監督式訓練 | 0.4859 | 33 | 309 |
| 幾何五近鄰 | 0.6005 | 0 | 328 |
| N96 窮舉參考 | 0.6802 | 0 | 480 |

物理獎勵比凍結模型好，但幾何近鄰在此資料上仍有更高平均獎勵。改成另一種英文題述時，原策略在 480 題全部選擇不開孔。評估時應同看獎勵、違規數、最佳方案命中數與題型轉移。[原始評分](reward/report/summary.csv) · [改寫與繁中測試](reward/report/transfer.csv)

```bash
# 看一筆可供自訂訓練器讀取的樣本，不需安裝 PyTorch
python3 reward/tools/export_jsonl.py --one
```

訓練 840 題、驗證 120 題。兩個留出測試組各 240 題。訓練及選模用 N32，最後才用 N96 評分。[訓練指南](docs/slm-training.md) 提供 JSONL 匯出、損失函數、資料防洩漏與重訓步驟。

## 論文與離線工具

| 研究 | PDF | 可編輯稿 | 成本表 | 互動檢視器 |
|---|---|---|---|---|
| 裂縫逐步擴展 | [51 頁](growth/thesis/BEM_Path.pdf) | [Word](growth/thesis/BEM_Path.docx) | [Excel](growth/thesis/BEM_Path_Cost.xlsx) | [路徑與誤差](growth/thesis/BEM_Path.html) |
| 選擇性加密 | [5 頁](adaptive/paper/BEM_Agent.pdf) | [Word](adaptive/paper/BEM_Agent.docx) | [Excel](adaptive/paper/BEM_Agent_Cost.xlsx) | [網格決策](adaptive/view/BEM_Agent.html) |
| 物理獎勵 | [6 頁](reward/paper/BEM_Study.pdf) | [Word](reward/paper/BEM_Study.docx) | [Excel](reward/paper/BEM_Cost.xlsx) | [選孔與題型](reward/view/BEM_Lab.html) |

GitHub 會顯示 HTML 原始碼或檔案大小提示。請用 **Download raw file** 下載，或直接在本機開啟上表的 HTML。三個檢視器都內含數據。網頁只重播封存結果，實際求解需執行程式。

## 下一階段與獨立審稿

五張 Issue 都指定同一個[研究基準版本 `111ed036292b`](https://github.com/trionnemesis/bem-physics-reward/tree/111ed036292bbc6e52a2650a395c01d288b9f649b3f21e9b39e896761e8b1b8a)，附有取回版本的指令、原始資料、比較方法和完成條件。要做獨立審稿，建議先單獨交付第 1 題。要延伸裂縫成長研究，建議先做第 2 題，因為 24 條配對路徑中，改變步長產生的差距大於網格加密產生的差距。

| 接手角色 | 研究問題 | 預期交件 |
|---|---|---|
| [#1 獨立審稿](https://github.com/trionnemesis/bem-physics-reward/issues/1) | 「省下 90%」在哪些條件成立？ | 獨立計分器、逐項證據表、首輪審稿報告 |
| [#2 破壞力學](https://github.com/trionnemesis/bem-physics-reward/issues/2) | 先縮短循環步長，還是先加密網格？ | C++ 控制器、同循環數比較、成本與誤差曲線 |
| [#3 代理決策](https://github.com/trionnemesis/bem-physics-reward/issues/3) | 相同 H 預算下，風險選時能勝過固定與隨機排程嗎？ | 配對試驗、多種子結果、超支與失敗紀錄 |
| [#4 SLM 訓練](https://github.com/trionnemesis/bem-physics-reward/issues/4) | 題述、語言和裂縫幾何改變時，獎勵還能維持嗎？ | 分組與防洩漏測試、逐題預測、泛化比較 |
| [#5 工程驗證](https://github.com/trionnemesis/bem-physics-reward/issues/5) | 減重 20% 又保留 95% 起裂載重的條件為何？ | 可行範圍、其他失效模式、實體驗證計畫 |

[接手指南](docs/review.md) 有兩份可直接交給研究模型與審稿模型的任務說明。兩個角色請分開工作，先保留獨立判決，再對照結果。未改善、超出預算或證據不足都應記錄。

## 資料與研究範圍

各研究目錄的 `data/` 存放輸入、`src/` 存放 C++、`report/` 保存原始實驗結果。新結果寫入各階段的 `runs/` 或 `results/`。

這是以合成試片進行的數值研究。保留 95% 起裂載重不能推論整板極限強度或實際疲勞壽命。未包含早期 Fortran 90 原碼、個人附件或 Qwen 原始權重。模型出處與適用條款見 [NOTICE](reward/data/NOTICE.txt) 與 [Qwen 授權](reward/data/QWEN-LICENSE.txt)。研究設計、程式、複核及文稿整理使用 OpenAI Codex 協助。
