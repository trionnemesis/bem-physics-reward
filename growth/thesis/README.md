# 使用這份大學專題報告

[回專案首頁](../../README.md) · [回擴展試驗](../README.md) · [論文 PDF](BEM_Path.pdf) · [Word](BEM_Path.docx) · [成本試算](BEM_Path_Cost.xlsx) · [離線檢視器](BEM_Path.html)

列印版與 Word 版來自相同文稿。封面身分欄位刻意留白。若學校有自己的封面、標誌、口試簽名頁或授權頁，請套用正式範本。編輯後確認內文頁碼、公式換行、目錄與圖表目錄。圖表使用繁體中文字型。不同系統字型替代可能改變分頁。

## 快速看懂試驗

1. 先看摘要與第 4.2 節。把每一條路徑上最偏離的位置先找出來，再對 384 個最大值取 P95。
2. 在離線檢視器點「播放」，查看附錄 C 對應的 Z-732903-0004A。第 4、6 步會變成加密。加密只改變即將走的一步，不會把舊頂點移回參考路徑。
3. 選「全批最大偏差」檢查固定剪力案例，再改為「雙網格外推」或「學習修正，不加密」。用相同單位比較才能看出模型修正的貢獻。
4. 點選「兩塊試片」查看實際未達 90% 的一批。再選「另抽等量」，查看新一批 384 條路徑。按「下載本條 CSV」可另存選取策略的 16 步與同一批全程參考，含尖端座標、方向、應力強度、步長和偏差。瀏覽器版為縮減檔案大小，座標等欄位取小數點後十位。精確重算請使用原始 CSV。
5. 展開試片步數比較。先選 S-732903-0001F 查看全程細算的步進差，再換 Z-732903-0004A。圖的兩軸使用相同尺度。數值差小時以表列 µm 為準。
6. 在成本表將重複批數改為 1、2、17，查看重用模型和一次建模後部署的差異。批次大小不同須另外看「批量與細算預算」工作表。

## 自行重畫圖與重建 Word

日常編輯直接使用 DOCX 即可。若需在 Linux 重建，建議 Python 3.12、Pandoc 3.1 以上、Noto Sans CJK TC 與 Noto Serif CJK TC。建立虛擬環境後，在儲存庫的 `growth/` 目錄執行。

```sh
python3 -m venv .venv-doc
. .venv-doc/bin/activate
python3 -m pip install -r thesis/requirements.txt
python3 thesis/figures.py runs/figures
python3 thesis/manuscript.py runs/figures runs/paper
```

- 圖表取自封存資料。使用 `matplotlib` 與 `fontTools`，Linux 上若有 Noto 字型集，程式會選用繁體中文成員。Word 西文字型優先採 Times New Roman，數學式為原生可編輯公式，使用 Pandoc 轉換。
- `manuscript.py` 將封存的定稿、表格、圖像、公式、原生書籤和頁碼欄位組成 `runs/paper/BEM_Path.docx`。`references.json` 保存核對過的 15 筆 DOI 及必要書目資訊。`page_numbers.json` 是定稿版的快取頁碼。內容或排版有變時請更新 Word 欄位。前置頁的羅馬數字目錄連結按此版配置。
- 重建程序用來追溯這次試驗的文稿。程式有由 CSV 計算的表，也有依本次結果撰寫的段落與標註。換試片、門檻或參考網格後，應重算並逐項重寫分析。
- 有安裝 LibreOffice 的電腦可再執行 `soffice --headless --convert-to pdf --outdir runs/paper runs/paper/BEM_Path.docx`。軟體版本及字型不同可能使輸出略有差異。

## 交付前的個人檢查

確認校系格式、學術誠信與 AI 揭露規定，並親自執行範例和核對結果。準備說明為何要用帶符號的 II 型分量、為何不能把節省 H 次數等同省時、為何加密不消除過去的偏差，以及採用固定循環區塊對結果的限制。文稿沒有代填簽名、學校或實驗量測資料。
