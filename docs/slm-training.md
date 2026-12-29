# SLM 訓練導讀｜把 BEM 變成五個可驗算的動作

[首頁](../README.md) · [破壞力學](fracture-mechanics.md) · [重現與獨立審稿](review.md) · [研究短文](../reward/paper/BEM_Study.pdf)

給模型一塊有裂縫的板，要求它選擇保有至少 95% 指定裂縫起裂載重的最大孔。每個幾何都能離線求出五個方案的結果。因此可以直接計算單步期望獎勵的梯度，再和抽樣式策略梯度、監督式訓練及不用語言模型的近鄰方法比較。

**實際更新的只有 4,485 個參數**。Qwen2.5-0.5B-Instruct 的 24 層主幹全部凍結。`growth/` 和 `adaptive/` 的數值代理各自獨立，SLM 沒有控制它們的裂縫方向、長度或網格。

## 1　先重訓，再看一個決策

在儲存庫根目錄執行。已有 C++17、OpenBLAS、GNU Make 及 Bash 時，這幾步全程離線。

```bash
make slm
bash reward/extras.sh quick
OPENBLAS_NUM_THREADS=1 ./reward/predict reward/results/quick/exact.adapter reward/data/p0.tsv 44 66 16
```

- `make slm` 用快取的 Qwen 分數和特徵，從零重訓修正層。產物在 `reward/results/quick/`。同一模式重跑會覆寫這個工作目錄，原始 [report/](../reward/report/) 保留。
- `extras.sh` 增加題述改寫、繁中轉移及首次偏轉的比較。`predict` 從快取找指定幾何並以 BEM 驗算五個動作。快取只含已生成的 1,440 題。
- 範例 `44_66_16` 表示水平裂縫中心在 (44, −66) mm，半長 16 mm。模型選 C。訓練採直進準則，N96 對 A 至 E 的獎勵為 `[0, 0.25, 0.50, 0.75, 1]`。允許首次轉向會變成 `[0, 0.25, 0.50, -1, -1]`。兩種準則請分開評分。[五案驗算](../reward/report/example.txt)

## 2　只取開發資料給自己的訓練器

```bash
python3 reward/tools/export_jsonl.py --one
python3 reward/tools/export_jsonl.py --check
mkdir -p runs/slm
python3 reward/tools/export_jsonl.py --split train > runs/slm/train.jsonl
python3 reward/tools/export_jsonl.py --split val > runs/slm/val.jsonl
wc -l runs/slm/*.jsonl
```

[匯出器](../reward/tools/export_jsonl.py) 使用 Python 標準函式庫，逐行輸出一個幾何。應得到 840 筆訓練資料、120 筆驗證資料。它只讀 N32，沒有測試組匯出選項。輸出為本專案定義的五選一資料格式，接入其他訓練器時需自行映射欄位。

| 欄位 | 送給誰 | 使用方式 |
|---|---|---|
| `id`、`split` | 資料管線 | 對照與分組，同一幾何的所有動作、改寫與不同網格始終同組 |
| `messages` | 模型 | 英文 system 與 user 兩則文字，套用原模型的聊天模板 |
| `assistant_prefix`、`completions` | 模型與評分器 | 生成提示後接 `Answer:`，逐一比較 `" A"` 至 `" E"`，保留開頭空白 |
| `mass_removed_pct` | 動作解碼 | 依序為 0、5、10、15、20，單位為百分點 |
| `retention_n32`、`rewards` | 獎勵函數 | 各五個值，僅用於計算回饋，禁止拼入提示詞 |
| `best_index_n32` | 監督式對照 | 0 起算的最佳動作索引，不可作為推論特徵 |

例如要把模型輸出的代碼換成獎勵，只需從紀錄的同一個位置取值。

```python
import json

with open("runs/slm/train.jsonl", encoding="utf-8") as f:
    row = json.loads(next(f))
assert len(row["completions"]) == len(row["rewards"]) == 5
j = row["completions"].index(" C")
print(row["id"], row["mass_removed_pct"][j], row["rewards"][j])
# 30_42_10 10 0.5
```

若要復現原方法，需對**同一提示下的五個動作**重新正規化。對開放式生成，另訂無效輸出、拒答與多詞元答案的處理方式，並報告解析失敗率。

## 3　資料分割與可見範圍

分組規則依表中順序比對，命中即停止。`d` 是正距離，幾何中心的 y 座標為 `−d`。同一題的五個動作合起來算一筆。

| [幾何分組](../reward/src/design.hpp) | 規則（mm） | 題數 | 用途 |
|---|---|---:|---|
| `far` | d ≥ 102 | 240 | 距離外推，N96 最後評分 |
| `interior` | x 為 36、44、54、64 | 240 | 位置內插，N96 最後評分 |
| `val` | x 為 40、60 | 120 | 以貪婪動作的 N32 平均獎勵選模 |
| `train` | 其餘 | 840 | 以 N32 計算獎勵及更新參數，估計特徵的均值與標準差 |

- [N32](../reward/data/n32.csv)、[N64](../reward/data/n64.csv)、[N96](../reward/data/n96.csv) 各有 7,200 筆候選方案。N64 用於檢查網格敏感性。原始檔各含全部分組，切勿把全部列隨機分成訓練與測試。
- `reward/data/p0.tsv`、`p1.tsv`、`p2.tsv` 分別對應英文原題、英文改寫與繁中。每列無標頭，依序為 id、五個原始 logits、896 個最後位置的隱向量分量。三份快取均包含全部分組。只用 p0 做主訓練。
- [文字模板](../reward/tools/reference.py) 與 [固定分詞結果](../reward/src/prompts.hpp) 一一對應。原模型的五個候選詞元 ID 依序為 362、425、356、422、468。換模型、語言或數字格式時，必須重新分詞與編碼，並檢查接在完整前綴後的實際詞元。

## 4　從獎勵到梯度

動作 $j=0,\ldots,4$ 分別代表 A 至 E。$S_j$ 為有孔相對於無孔的裂縫起裂載重保留率。先照[破壞準則](fracture-mechanics.md)算出 $S_j$，再明確指定違規成本。

```math
R_j=\begin{cases}j/4 & S_j\ge0.95\\-1 & S_j<0.95\end{cases},
\qquad \ell=z+Wu+b,\qquad p=\operatorname{softmax}(\ell).
```

$z$ 是五個原始分數，$u$ 是只用訓練集標準化的 896 維隱向量。$W$ 為 5 × 896，偏置 $b$ 為 5 維。原始語言模型權重不變。以全部動作求和，最小化

```math
\mathcal L=\frac{1}{n}\sum_{i=1}^n
\left[-\sum_j p_{ij}R_{ij}+0.08\sum_j p_{ij}\log p_{ij}\right]
+0.005\bigl(\|W\|_F^2+\|b\|_2^2\bigr).
```

`exact` 的「精確」指五個動作的期望可完整求和。網格離散與指定的破壞準則仍會影響回饋。訓練全批次 Adam，學習率 0.003，從零初始化，共 150 次更新。每 5 次檢查驗證集貪婪動作的平均獎勵，同分保留較早版本。`exact` 選第 110 次，`sft` 選第 15 次。詳見 [梯度和參數更新](../reward/src/policy.hpp)、[選模及讀取細網格標籤的順序](../reward/src/train.cpp)、[訓練曲線](../reward/report/history.csv)。

## 5　評分時最容易漏掉什麼？

| 方法 | 使用的資訊 | 480 題平均獎勵 | 違規題數 | 最佳動作命中 |
|---|---|---:|---:|---:|
| `frozen` | 無更新 | 0.1953 | 21 | 89 |
| `shuffled` | 打亂訓練題與獎勵的對應 | 0.1307 | 51 | 58 |
| `exact` | 五動作期望獎勵 | 0.4745 | 20 | 226 |
| `sft` | 最佳動作交叉熵 | 0.4859 | 33 | 309 |
| `knn` | 幾何五近鄰 | 0.6005 | 0 | 328 |
| `coarse_search` | 部署時每題查五個 N32 答案 | 0.6734 | 2 | 478 |
| `oracle` | 每題五個 N96 答案 | 0.6802 | 0 | 480 |

- 監督式方法命中更多，違規也更多。幾何近鄰在此規則網格很強。直接搜尋需計入求解成本。另有五個種子的抽樣對照，每題抽四個動作，用其餘三個的平均獎勵作基準。[分組結果](../reward/report/summary.csv) · [逐題預測](../reward/report/predictions.csv)
- 同一 `exact` 換英文題述時，480 題全選 A，零違規也零獎勵。換繁中時，平均獎勵 0.0354，違規 196 題。**改寫與幾何外推要分開測**。[題型轉移](../reward/report/transfer.csv)
- 已公開的 480 題適合重現與除錯。若依這些結果改動模型，下一輪需另外封存未見幾何與模板，先固定選模規則，再開封評分。新的 SLM 若使用工具呼叫，也應列出求解次數、訓練及推論成本。

## 6　要重算 Qwen 特徵時

```bash
bash reward/run.sh physics   # 只重建三種網格的資料，沿用快取重訓
bash reward/run.sh full      # 首次會下載原權重並重建兩種英文特徵
bash reward/extras.sh full   # 接續上一步，重建繁中特徵並評分
```

完整模式需要 `curl`、CA 憑證及約 988 MB 的權重下載。[下載腳本](../reward/tools/model.sh) 固定模型版本並驗證 SHA-256。主實驗採 C++ 前向推論。選用 Hugging Face / PyTorch 獨立比對的安裝與指令見 [METHODS](../reward/METHODS.md)。[模型版本與來源](../reward/data/NOTICE.txt) · [上游授權](../reward/data/QWEN-LICENSE.txt)
