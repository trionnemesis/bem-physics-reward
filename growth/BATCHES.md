# 同一模型換批次的驗證

主試驗以 128 個獨立幾何為一批。若每次只跑幾塊，平均節省率可能低估實際 H 用量。`report/small` 完整保留另一個種子 732905 下六條路徑的部署與全程答案。代理用了 24／96 次 H，節省 75%。兩個幾何分別需要 13、11 次 H。批次最大偏差為 0.004699 mm，位置誤差合格。

後續另取種子 732906，S 與 Z 各 64 塊，所有方法和主批次相同。事前補充說明見 [REPLICATION.md](REPLICATION.md)。檔案位於 `report/repeat`。為避免沿用舊答案，請用不同的路徑重跑。

```sh
mkdir -p runs
dest=$(mktemp -d runs/replay.XXXXXXXX)
bash tools/repeat.sh "$dest/repeat" blind
bash tools/repeat.sh "$dest/repeat" reference
python3 tools/batches.py "$dest/repeat/blind/agent/paths.csv" "$dest/repeat/batch"
```

若只想看兩批主試片庫的預算組合分布，不需要重跑 BEM。

```sh
out=$(mktemp -d)
python3 tools/batches.py report/blind/agent/paths.csv "$out/main"
python3 tools/batches.py report/repeat/blind/agent/paths.csv "$out/repeat"
```

輸入是**每條路徑的部署次數表**。每塊先合計三條歷程的 H 數。每次在 S、Z 各不放回等機率抽 k 塊，保留整塊的全部 48 步。兩族選擇的總數為 C(64,k)²，H 超過 96k／10 時未省足 90%。程式用整數比較 `10*H > 96*k`。演算法每加入第 i 塊時，反向掃描已選塊數，將少選一塊時的各種次數加到加入這塊以後的次數分布。最後將兩族的分布做離散卷積。

- `batches.csv` 含各批量的總組合數、未達數、百分比、最低節省率與最大 H 需求。
- `histogram.csv` 含各批量下，使用特定 H 次數的完整組合數。計數可能超過試算表 15 位有效數字，需精確計算時以 Python 整數讀取。
- 機率分母限定於各個固定試片庫。各種子集並不獨立，不能用組合總數代替樣本數。這也不能估計其他試片分布下的工程可靠度。

## 補充重複試驗的結果

| 群體 | H／全程 H | 節省率 | 逐條最大距離 P95 | 最差距離 | 個別未省足 |
|---|---:|---:|---:|---:|---:|
| 全部 384 條 | 393／6,144 | 93.60% | 0.005440 mm | 0.010669 mm | 93 條 |
| Z-A 64 條 | 47／1,024 | 95.41% | 0.004399 mm | 0.006927 mm | 6 條 |

兩組皆符合事前的精度與求解次數門檻。若只從這個試片庫中每族各抽一塊，4,096 種組合中有 955 種未省足 90%，占 23.32%。改為每族各抽八塊時，這個比例為 3.15%。詳細資料見 `report/repeat/batch/batches.csv`。

另於兩批各使用相同的試片分層重抽方法。第二批節省率的 95% 重抽區間為 92.24% 至 94.84%，最大同步距離 P95 的區間為 0.004801 至 0.006043 mm。代理與等次數隨機排程的平均最大距離之差為 −0.0430 µm，重抽區間為 −0.1119 至 0.0175 µm，包含零。保留兩批獨立結果，無法確認代理選時的優勢。此為描述性補充分析。

`tools/repeat.sh` 在全程解計分後另呼叫 `python3 tools/analysis.py 輸出目錄 --paths-only` 產生等規模試驗的重抽與逐步表。程式使用原始的 5,000 次層內重抽程序。重跑時指定新的輸出目錄，避免覆寫封存結果。
