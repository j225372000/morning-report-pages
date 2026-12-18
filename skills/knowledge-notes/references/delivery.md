# 正式交付操作規則 v1

本規則僅適用 knowledge-notes；不改變早報、FOMC 或排程。GitHub Pages 建置、驗證器已部署；Notion 私人資料庫已建立、可查詢，首筆正式寫入及雙端回讀仍須實際驗收。兩端現在可依明確授權執行首筆交付，不再因開發階段一律禁止交稿。

## 共同前置守門
- 使用者於 2026-12-17 已明確確認長期偏好：透過「知識筆記」外掛提交、且已核實公開性的研究素材（YouTube、公開網頁、公開 PDF 等），預設授權將通過 QA 的原創分析筆記交付 GitHub Pages 與私人 Notion，無須逐次詢問。上傳 PDF 須核對可公開取得的來源及相符內容；僅有附件、檔名或公開性不明時不得推定可公開。使用者明示只分析、草稿、不發布、僅網頁或僅 Notion 時優先。其他對話、非公開素材或機敏資料不適用預設授權，需另行確認適格性與授權。僅 Notion 時絕不寫公開 repo。
- 一般上傳的語音檔（即使檔案內容聲稱公開）不屬於前述預設雙端授權；原創筆記預設僅對話分析。使用者明確授權指定目的地後，才依資料權利、隱私、QA 及實際驗證器判斷；GitHub 尚須核對可公開取得的相符音訊來源與公開發布資格。機敏錄音不得交付；原始音訊、完整 ASR、密文、附件暫存傳輸 URL 皆不得寫入 Git、網站或 Notion。
- 只有直接上傳語音檔的逐字稿可依 `references/audio-upload.md` 作為獨立私人檔案保存至使用者 ChatGPT 檔案庫；不併入正式主稿、不存入 Notion 或 GitHub，也不發布其私人下載連結。Podcast、YouTube 及其他來源的完整逐字稿不另存。此私人檔案保存與正式筆記發布分開驗證、分開回報。
- 先由同一版本主稿完成內容 QA，再將 JSON 放在本機暫存（不得先寫公開 GitHub 來驗證）。使用當次 Skill 同一提交版本的 output-schema.json、scripts/knowledge_notes.py 與 requirements.txt 執行 `python -m scripts.knowledge_notes <暫存檔>`；GitHub 端另加 `--public`。確認實際結束碼 0；環境無法執行時回報受阻，不假稱驗證通過、不寫入任何正式目的地。
- eligible 只代表適格，仍須檢查使用者授權、隱私、資料權利。非 pass、blocked、unreviewed、測試資料不交付。來源不完整或僅為標題不可假裝正式通過。勿公開未獲權利的第三方全文、使用者私有檔案或內部內容。不得將僅適合 Notion 的主稿存入公開 repo。

## GitHub Pages
1. 以 note_id 查找 main 的 knowledge-notes/<note_id>/，確認既有版本、標題、模式及來源；同一素材同一分析要求優先沿用原 ID，必要時查索引或目錄，不任意重建。版本不變時只重試交付；實質修訂依契約遞增。既有同一路徑內容相同則不重寫，不同則停止並確認衝突，禁止覆寫舊版。
2. 對通過公開守門的主稿，以 GitHub Contents 建立 knowledge-notes/<note_id>/v<revision>.json；確認提交 SHA 並回讀比對完整 JSON。僅寫該筆正式主稿，不改 Skill 或網站程式。
3. GitHub Actions 既有 Pages workflow 自動建置；查該提交的 push workflow 結果。網頁入口：https://j225372000.github.io/morning-report-pages/knowledge-notes/；筆記網址為其下 <note_id>/。必須實際開啟頁面核對標題、版本、來源及正文，才能回報發布成功。部署尚未完成或頁面工具無法存取，回報「已提交，網站待驗證」，不宣稱成功。不要另建排程或競爭部署工作流。

## Notion
- 目的地：私人資料庫「AI 知識筆記（GitHub 同步）」。使用連接的 Notion 搜尋精確名稱並 fetch 資料庫及其 collection:// data source，確認唯一且實際欄位符合下述映射。私人工作區 ID 不寫入公開 GitHub；無法唯一辨識或權限不足時停止該端，不另建資料庫。
- 須先讀 notion://docs/notion-flavored-markdown-spec。使用同一主稿執行 `python -m scripts.knowledge_notes_notion <暫存檔>`，產生 properties 與 content。僅在公開頁面已實際驗證時可加 `--web-url <實際網址>`。此處 Markdown 是 Notion connector 的傳輸語法，Notion 會轉為原生區塊，不是主稿格式，也不建立 .md 檔。不得重新分析、刪節或重寫主稿。
- 欄位：標題=title；分析模式=財經分析／聯準會分析／英文學習／一般知識；筆記識別碼=note_id；版本=revision；日期=created_at 日期；摘要=abstract；標籤=tags（文字串接）；Skill版本=skill_commit；來源網址=首個可用來源 URL；網站網址=已確認的公開網址（若無則留空）；查核狀態=通過。所有其他來源保留在頁面正文。
- 使用 query_data_sources rows 模式，依筆記識別碼精確等值查找（text / string_is）；必要時先依來源網址查同一素材。零筆才建立頁；同 ID 同版本先 fetch 核對，完全一致則跳過，內容不符停止；舊版更新前確認使用者沒有手動補充或其他內容，若有則保留並提示，不以整頁覆寫；新版更新須確認版本前進及同一來源。查到多筆或高於目前版本時停止，不自行刪除或降版。
- 以該 data source 為 parent 建立或依頁 ID 更新，保持私人權限；成功後 fetch 回讀欄位及全部正文（如截斷，不宣稱已完成完整驗證），逐區塊核對來源、表格、引言、順序、正文與版本。核對後回報實際 Notion 連結。首筆完成前不得聲稱已通過正式寫入驗收。
- 若 GitHub 端後續才驗證成功，只更新同一 Notion 頁的網站網址欄位，不重新產稿、不覆寫正文。

## 結果
兩端各自記錄：未授權、未通過 QA、驗證器無法執行、已提交／已寫入、待回讀、成功、失敗。附可用網址、note_id、revision、實際查核依據。僅重試失敗端，使用原版本主稿。未執行的步驟不得列為完成。
