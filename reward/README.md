# 用 C++ 把裂縫分析變成語言模型的訓練回饋

[回專案首頁](../README.md) · [SLM 訓練指南](../docs/slm-training.md) · [破壞力學指南](../docs/fracture-mechanics.md)

本頁指令從 `reward/` 執行。在儲存庫根目錄可以直接使用 `make slm`。

在一塊 200 × 400 mm 的板材上，從 0%、5%、10%、15%、20% 五個減重率中，挑出指定裂縫起裂載重仍保留至少 95% 的最大開孔。這個小實驗把兩件事分開測量。

1. **力學能回答什麼？** 用二維彈性邊界元素法（BEM）求兩端的應力強度因子，分別檢查直進與首次偏轉。
2. **模型學到了多少？** 用 BEM 給的獎勵訓練小型語言模型的輸出層，與監督式訓練、幾何近鄰及直接求解比較。

本試驗使用合成水平直裂縫，研究起裂及單步選孔。若要追蹤鋸齒裂縫逐步成長，請見 [growth](../growth/README.md)。本研究無法判定零件安全。

## 隨附的研究短文與預算

- [研究短文 PDF](paper/BEM_Study.pdf) 共六頁。第 2 節從力學推導保留率，第 4 節比較模型，第 5 節檢查裂縫偏轉，第 6 節列出成本。
- [可編輯 Word 稿](paper/BEM_Study.docx) 含公式、圖表和文獻腳註。
- [可調整的 Excel 成本表](paper/BEM_Cost.xlsx) 可在淡黃色欄位改電費、瓦數、每月重跑次數、雲端試算條件和匯率。

## 不編譯也能先看

用本機瀏覽器開啟 [view/BEM_Lab.html](view/BEM_Lab.html) 即可。這張圖把 1,440 個離散幾何、兩種起裂準則與三種題型下的提案封裝在單一檔案，無網路請求。可先切換「36 mm」與「44 mm」觀察差異，再試著切換繁中題目。瀏覽器只負責繪圖與篩選。要從參考數據重新產生此圖，執行下列指令。

    make explore
    ./explore report data view/template.html my_lab.html

## 第一次執行

主實驗從求解器、Qwen 前向推論、獎勵計算到 Adam 更新均為 C++17。Bash 負責依序執行。測試環境為 x86-64 Linux。Windows 可使用 WSL2 的 Ubuntu。使用 Debian 或 Ubuntu 時，先安裝編譯器及含 LAPACK 的 OpenBLAS 開發套件。

```bash
sudo apt-get update
sudo apt-get install -y build-essential libopenblas-dev curl ca-certificates
bash run.sh quick
```

若已安裝相依套件，可直接執行最後一行。安裝好系統套件後，快速與力學模式都可離線執行。無須 GPU、Python、付費 API 或金鑰。原始碼預設用 GCC、OpenMP 與 LP64 OpenBLAS。遇到 `cannot find -lopenblas`，請先確認已安裝 `libopenblas-dev`，只有執行期函式庫會缺少連結名稱。

| 指令 | 重算的部分 | 此次主階段秒數合計 | 產物 |
|---|---|---:|---|
| `bash run.sh quick` | 使用隨附的力學資料與模型特徵，重訓、評分 | 3.94 | `results/quick/` |
| `bash run.sh physics` | 另重算 3 組 BEM 網格與選擇性加密 | 89.40 | `results/physics/` |
| `bash run.sh full` | 另下載並驗證權重，以 C++ 重新編碼兩種英文題目 | 952.97 | `results/full/` |

每次重跑會更新相同模式的輸出，隨附的 `data/`、`report/` 不變。只需選一列。完整模式下載 988,097,824 bytes 的 Qwen2.5-0.5B-Instruct，保存在 `models/`。只在檔案不存在時下載，每次檢查 SHA-256，儲存庫不含原始權重。相關授權及版本見 `data/NOTICE.txt` 和 `data/QWEN-LICENSE.txt`。

時間是各程序計時紀錄之和，排除編譯、下載、測試、單例示範、事後診斷與獨立複核。此處主機為 AMD EPYC 9V74，4 核心配額、16 GiB 上限，編碼程序最高約 1.46 GiB。一般使用建議 4 個 CPU 執行緒、8 GB RAM、完整模式保留 3 GB 磁碟空間，屬規劃建議，未在該規格實測。可用 `THREADS=2 bash run.sh physics` 降低平行度。BLAS 預設每個 BEM 工作單執行緒，編碼時才改用多執行緒。不同處理器與 BLAS 可能導致浮點末位及近乎平手的動作不同。

## 不同裂縫位置下的減重上限

以下範例使用訓練好的權重，先做一次模型提案，再用細網格重新求解五案。輸入順序是裂縫中心的水平座標 x、**向下的正距離 d**、裂縫半長 a，單位皆為 mm。孔中心固定在板中心上方 100 mm。

```bash
export OPENBLAS_NUM_THREADS=1
./predict report/exact.adapter data/p0.tsv 36 66 16
./predict report/exact.adapter data/p0.tsv 44 66 16
./predict report/exact.adapter data/p0.tsv 54 66 16
```

| x | 模型提案 | 減重 20% 時直進保留率 | 減重 20% 時轉向保留率 | 五案中最大可減重（直進／轉向） |
|---:|---:|---:|---:|---:|
| 36 | 20% | 109.88% | 96.69% | 20%／20% |
| 44 | 10% | 95.15% | 85.04% | 20%／10% |
| 54 | 5% | 81.19% | 74.51% | 5%／5% |

`straight_S` 是直進假設下的臨界載重比，`MTS_S` 使用最大環向應力準則，`abs_angle_deg` 為控制尖端初始偏轉角的絕對值。對每一準則均使用相同裂縫的無孔板作臨界載重基準。數值大於 1 表示開孔使指定裂縫的驅動力減少。孔緣起裂、淨截面降伏、接觸、疲勞、屈曲及其他破壞機制仍待另行驗算。20% 減重使通過孔心的淨寬只剩原寬約 28.64%。

快取只涵蓋 x 從 30 至 68 每隔 2，d 從 42 至 108 每隔 6，a 從 10 至 20 每隔 2。想測試範圍內的其他整數點，可先執行 `bash tools/model.sh`，再將指令中的 `data/p0.tsv` 改成 `models/model.safetensors`。超出格點的結果未納入論文統計。若改用 `results/quick/exact.adapter`，就會讀取自己重訓得到的參數。

## 預期的主要結果

主實驗訓練時只用直進準則。凍結 Qwen 的 24 層，在 A 至 E 的下一個詞元分數加上 4,485 個可訓練參數。這是離散單步策略的後訓練，沒有自由文字生成、全模型微調或多步自主搜尋。

| 方法 | 測試題數 | 平均獎勵 | 未達標 | 命中最大可行方案 |
|---|---:|---:|---:|---:|
| 凍結 Qwen | 480 | 0.1953 | 21 | 89 |
| 期望物理獎勵，驗證第 110 步 | 480 | 0.4745 | 20 | 226 |
| 同一輸出層的監督式訓練 | 480 | 0.4859 | 33 | 309 |
| 幾何五近鄰 | 480 | 0.6005 | 0 | 328 |
| 細網格直接求解 | 480 | 0.6802 | 0 | 480 |

最後一列使用測試幾何的求解結果，是本題五個離散選項的參考上限。這個規模下直接求解很便宜。只需要做設計時，先用 BEM 驗算。研究 LLM 時，請保留幾何近鄰和改寫題目的測試。

## 加做兩個探索性檢查

先跑主實驗，再用相同模式執行下列指令。缺少該模式輸出時會先跑主實驗。

```bash
bash extras.sh quick
```

- `kink.csv` 和 `sensitivity.csv` 重新用最大環向應力準則評估每個動作及既有提案。權重不變，480 題中有 148 題改變最佳動作。報表的 `oracle` 仍採直進方案，`MTS_oracle` 才依轉向準則重選。
- `transfer.csv` 比較原英文、改寫英文與繁體中文題目。原始模型、未校正輸出層與利用訓練題平均位移校正的版本分列。校正不讀取測試標籤。
- 改成 `bash extras.sh physics` 可用自己重算的 BEM 數據。改成 `bash extras.sh full` 還會從原權重重算繁中題目特徵。這是選做項目，獨立於主實驗計時。繁中編碼約 532 秒，分析兩項探索性結果約 2 秒。

繁中題型未校正時平均獎勵 0.0354，有 196 題未達標。只扣掉訓練組五個分數的平均位移後，平均獎勵 0.3651，仍有 52 題未達標。兩個測試組的幾何和原實驗相同，沒有只靠語言切換就能順利泛化的證據。

## 從哪裡開始讀程式

| 你想改什麼 | 入口 |
|---|---|
| 板材、孔洞、裂縫分布與資料分組 | `src/design.hpp`、`src/generate.cpp` |
| 邊界積分、裂尖奇異性、方向判準 | `src/bem.hpp`、`src/kink.hpp` |
| Qwen 前向推論、三種固定題型 | `src/qwen.hpp`、`src/prompts.hpp`、`tools/reference.py` |
| 五個動作的機率與梯度、Adam、近鄰 | `src/policy.hpp`、`src/train.cpp` |
| 驗算、敏感度及改寫診斷 | `src/predict.cpp`、`src/verify.cpp`、`src/kink.cpp`、`src/diagnose.cpp`、`src/transfer.cpp` |
| 指標數學定義、欄位、額外複核 | [METHODS.md](METHODS.md) |
| 主分析與探索性實驗的區別 | [PROTOCOL.md](PROTOCOL.md)、[EXTENSIONS.md](EXTENSIONS.md) |

`make test` 會做解析解、對稱性、獨立 FEM 參照值、開口與平衡、分組、獎勵、梯度與偏轉角測試。若想核對本機重跑和隨附報表，請執行 `bash tests/regression.sh quick`。這是同平台的逐位元嚴格比較，換浮點實作時請改看個別差異。若電腦有 Python 3，可選做 `python3 tools/audit.py results/quick`，以另一套程式核對報表。若改變幾何分布，請用新的留出試片獨立驗證。

