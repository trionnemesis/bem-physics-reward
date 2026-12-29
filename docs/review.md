# 研究重現與獨立審稿

[首頁](../README.md) · [破壞力學](fracture-mechanics.md) · [SLM 訓練](slm-training.md) · [開放研究題目](https://github.com/trionnemesis/bem-physics-reward/issues)

選定一個角色。**審稿者**先固定判準、獨立計分並寫出判決，再讀作者的解釋。**研究者**先把研究問題、預算、測試分組和停止規則寫進版本紀錄，再產生新測試答案。若是兩個模型分工，讓審稿模型在獨立工作目錄進行，首輪判決完成前不讀研究模型的推論或修改建議。

## 取得可引用的版本

```bash
git clone https://github.com/trionnemesis/bem-physics-reward.git
cd bem-physics-reward
# 接手特定 Issue 時，先執行該頁所列的 git switch --detach 指令
git rev-parse HEAD
git status --short
g++ --version
python3 --version
make integrity
```

以接手的 **完整 commit ID** 引用這次實驗。三項研究是從原研究工作區彙整的公開快照。論文或約定中的早期短版號屬原工作區，不能用公開版的提交日期證明當時的先後順序。原始約定可供比對，未在外部平台預註冊。舊測試答案已公開，作者當年的盲測流程可重播，新研究需另留未見資料。

Linux 或 WSL2 需要 Bash、Git、GNU Make、g++（C++17 與 OpenMP）、LP64 OpenBLAS 和 Python 3.10 以上。Debian / Ubuntu 可安裝 `git build-essential libopenblas-dev python3`。記下 BLAS 實作、執行緒、CPU 型號、可用記憶體與測量次數。固定 `OPENBLAS_NUM_THREADS=1`，外層平行度可用 `OMP_NUM_THREADS` 調整，`reward/run.sh` 另讀 `THREADS`。

## 選擇複核深度

| 想驗證的內容 | 根目錄指令 | 會重算什麼 |
|---|---|---|
| 檔案完整性 | `make integrity` | 三份 SHA-256 清單，無求解 |
| 最小例子 | `make example` | 從 CSV 計算三個具名案例，無編譯 |
| 作者提供的檢查 | `make audit` | 分組、獎勵、求解帳、力學、路徑指標與檢視器 |
| 真正跑一條路徑 | `make demo` | 代理與全程細算各自推進 16 步 |
| 批次重評 | `make paths` | 將六組既有軌跡與全程參考重新配對評分 |
| 重訓兩種決策 | `make slm`、`make holes` | 用快取重新訓練輸出層與選孔代理，重播評分 |
| 以上全部 | `make test` | 依序執行，不下載 Qwen 或重算整批高解析度解 |

下列選項可分別執行。完整批次較耗時，請依要複核的主張選擇。

```bash
# 逐步推進的歷史相依性、輸入檢查與模型重擬合
make -C growth -j2 all
python3 growth/tests/check_inputs.py
python3 growth/tests/check_history.py --reference
bash growth/run.sh refit

# 選孔的縮小版端到端求解，以及 SLM 同平台嚴格回歸
bash adaptive/run.sh smoke
bash reward/tests/regression.sh quick
```

```bash
# 各階段的完整主實驗，可分開跑
bash growth/run.sh full
bash adaptive/run.sh full
bash reward/run.sh physics     # 重建 BEM 資料，沿用 Qwen 快取
bash reward/run.sh full        # 包含原模型下載與英文特徵重建
bash reward/extras.sh full     # 完整模式後再加繁中、轉向與轉移分析
```

`growth/runs/`、`adaptive/runs/` 每次建立新目錄，`reward/results/` 相同模式重跑會覆寫。保留原 `report/`。完整主實驗不會自動重建所有追加試驗與論文。詳見 [額外批次與時間細化](../growth/README.md)、[直接要求 N192](../adaptive/SECONDARY.md)、[Qwen 與 FEM 獨立比對](../reward/METHODS.md)。僅重建 Qwen 特徵時才需準備模型權重，下載工具使用 `curl` 和 CA 憑證。不同 BLAS 的浮點尾差可能使逐位元比較失敗，需分開報告數值差、動作翻轉和結論是否受影響。

## 獨立審稿的最短路徑

`make test` 只能證明附帶檢查通過。獨立複核請另寫讀取原始 CSV 的計分器，先鎖定判準與程式雜湊，再開啟摘要、論文與作者的評分器。建議先回答以下三個問題。

### A　「減少 90%」的分母是什麼？

1. 先讀 [試驗約定](../growth/PROTOCOL.md)、[鎖定策略](../growth/LOCK.md) 與 [欄位定義](../growth/DATA.md)。把 [代理](../growth/report/blind/agent/steps.csv) 與 [全程參考](../growth/report/truth/reference/steps.csv) 依 `id,cycles` 一對一配對。檢查重複、缺步、非有限值、開口與首尾連續性。
2. 對每條取同步尖端距離的最大值，再選排序後第 `ceil(0.95 × n)` 筆。相對終點誤差的分母用**參考新增弧長**。分開計算全域方位的最短圓周角差與步長的相對差。全組及 Z-A 子組各自套用全部約定。
3. 直接加總每列 H，節省率為 `1 − ΣH代理 / ΣH參考`。分列 L、M、P、H、D、合計、牆鐘時間、建模和事後驗證。`wall_s` 包含 `setup_s`。分開看整批、每條、[第二批](../growth/report/repeat/) 和 [小批反例](../growth/report/small/)。
4. S、Z 兩族內各自按試片重抽，每塊保留 F、A、R 三條載重歷程。比較不同策略時使用相同抽樣索引。區間含零時，不能宣稱優越，也不能據此宣稱等效。

### B　選孔答對代表什麼？

以 [N96 兩端尖端係數](../adaptive/report/oracle/n96.csv) 重新算五案保留率，分開套用直進與 MTS。核對 [代理查詢紀錄](../adaptive/report/blind/straight/queried96.csv)，無孔基準也需計費。將誤放、少選與正確選擇分開。查閱 [N192 抽樣設計](../adaptive/report/dense/cases.csv) 時，區分臨界抽樣與隨機對照。臨界組翻案比例不能外推到所有試片。

### C　SLM 的提升來自哪裡？

由 [N96 五案](../reward/data/n96.csv) 和 [各方法選擇](../reward/report/predictions.csv) 的 `chosen` 重算獎勵、違規與最佳命中。只依 `id,action` 連接，勿直接沿用預測檔裡的答案。檢查 [分組邏輯](../reward/src/design.hpp)、[訓練及評分順序](../reward/src/train.cpp)、[改寫結果](../reward/report/transfer_choices.csv)。近鄰、直接查表、五案全算與模型推論所需資訊各異，須說明測試時可用的資訊和求解預算。

## 可以交給下一個模型的任務說明

**獨立審稿**

> 你是獨立審稿人。固定 Issue 指定的版本，保留原始資料。先列可被推翻的主張和通過條件，另寫最小計分器，從原始紀錄抽查正例與反例。先提交第一版判決，再讀作者解釋。逐項列出證據位置、預期值、實測值、差異、嚴重性和可重現指令。無法核對的主張標為證據不足。首輪不替作者修改論文。

**研究接手**

> 你是數值實驗負責人。從 Issue 指定版本另開研究分支，先重現基準並記錄差異。鎖定假說、資料分組、種子、計算預算、排除條件、主指標與失敗判準。新測試的模型輸出封存後才產生或讀取參考解。保留全部試片和失敗狀態，交付可執行程式、逐例資料、比較表與限制。若結果沒有改善，說明哪一項假說未獲支持。

## 交件格式

| 欄位 | 至少提供 |
|---|---|
| 版本 | 基準與研究分支 commit、軟硬體、執行命令、隨機種子及原始檔校驗值 |
| 證據 | 可執行腳本、資料來源、試片與步號、原值與重算值、數值容差 |
| 判決 | 每項主張標成「支持／需修正／證據不足」，區分影響結論、影響數值與文字問題 |
| 不確定性 | 分母、抽樣單位、配對區間、反例、失敗及缺失筆數、是否探索性 |
| 成本 | 各解析度呼叫數、一次性建模、部署、驗證、硬體與計時口徑 |
| 限制 | 數值參考、材料假設與可推論範圍，列出尚未取得的實體證據 |

發現錯誤時保留原檔，另附最小重現與修正前後對照。附上足以讓第三人重新計算的原始資料或產生指令。零改善、結果反轉與無法判定皆可作為完整研究結論。
