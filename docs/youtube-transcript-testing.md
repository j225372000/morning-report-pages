# YouTube 逐字稿擷取與驗收報告

## 既有方案

| 方案 | 觀察結果 | 判定 |
|---|---|---|
| yt-dlp | 影片資訊擷取遇到存取驗證，字幕步驟未執行 | 存取限制。原工作流程成功代表診斷檔寫出。[Actions](https://github.com/j225372000/morning-report-pages/actions/runs/50009011052) |
| youtube-transcript-api | RequestBlocked | 請求被擋，與上游記載的雲端 IP 限制一致。無法由此判定影片缺字幕。[Actions](https://github.com/j225372000/morning-report-pages/actions/runs/50006901148) · [上游 Issue](https://github.com/jdepoix/youtube-transcript-api/issues/613) |
| YouTube.js | get_transcript 回 HTTP 400 | 遠端拒絕該請求。紀錄不足以區分請求格式、客戶端相容性或影片狀態。[Actions](https://github.com/j225372000/morning-report-pages/actions/runs/50006901148) · [字幕方法 PR](https://github.com/LuanRT/YouTube.js/pull/1104) |
| Playwright | 兩個影片 ID 都遇到存取驗證 | 停在 YouTube 驗證畫面。[Actions](https://github.com/j225372000/morning-report-pages/actions/runs/50008531119) |
| YTT | pip 在當次環境找不到 yttranscript-mcp 的發行版本 | 套件安裝失敗，未執行字幕請求。[Actions](https://github.com/j225372000/morning-report-pages/actions/runs/50008531119) |
| Invidious | 測試實例的字幕列表回 HTTP 403 | 該實例拒絕存取。[Actions](https://github.com/j225372000/morning-report-pages/actions/runs/50009011206) |
| Piped | 測試實例的字幕列表回 HTTP 521 | 該實例的上游連線失敗。[Actions](https://github.com/j225372000/morning-report-pages/actions/runs/50009011206) |

核對上游 README、擷取器原始碼及相關 Issue／PR。當時的發行版本包括 [yt-dlp 2026.12.12](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.12)、[youtube-transcript-api 1.2.6](https://github.com/jdepoix/youtube-transcript-api/releases/tag/v1.2.6)、[YouTube.js 18.3.0](https://github.com/LuanRT/YouTube.js/releases/tag/v18.3.0) 與 [Invidious v2.20261114.0](https://github.com/iv-org/invidious/releases/tag/v2.20261114.0)。YouTube.js #1104 在查核時已關閉且未合併。Piped 的 GitHub latest release 端點未提供發行版。YTT 測試紀錄未提供可核對的上游 GitHub 專案。

english-learning 的 in_yt.py 透過 yt-dlp 列舉並下載字幕，再清理為純文字。可沿用它的字幕軌與語言選擇概念。新介面保留每個 cue 的時間位置。in_youtube.py 使用 YouTube Data API 的 videos snippet，回傳標題與說明。[原有字幕程式](https://github.com/j225372000/english-learning/blob/bb594eb/skills/in_yt.py)

## JSON 交接契約

`schema_version` 為 1。`video_id`、`source_url` 識別來源。`language` 是實際字幕軌的語言。`track_kind` 是 `manual` 或 `auto`。`duration_ms` 是影片長度。每個 `segments[]` 含 `start_ms`、`end_ms`、`text`，時間為從影片開頭起算的毫秒。保留原字幕順序的時間位置，重疊時間以聯集計入 `coverage.captioned_ms`。

`coverage` 另含首尾時間、最長內部空檔及最後時間與影片長度的比值。驗收門檻是一項涵蓋範圍檢查，包含至少三段可用字幕、尾段達影片 80%、首段在 60 秒或影片 10% 的較大值內、內部空檔不超過 90 秒或影片 20% 的較大值。這些指標不能證明每句話都完整。長影片另驗證片長至少一小時。沒有實際字幕、語言不符或遇到存取驗證時，工作流程回報失敗。

公開儲存庫的工作流程只輸出診斷欄位。需要交接全文時，可在有權處理字幕的私人儲存庫執行相同 workflow，將 JSON 存成保存一天的 Actions artifact，由具權限的 GitHub 連線下載 ZIP，解開 JSON 後當作知識筆記的來源。實際字幕及獲授權的私人交接尚未驗證。現有知識筆記 Skill、發布和 Notion 同步流程不需修改即可接收使用者提供的來源內容。

## 存取限制及下一個可驗證入口

若可編輯影片字幕，可以使用 YouTube 官方 OAuth 字幕下載 API，在免費配額內測試。此方法需要影片字幕編輯權限，現階段缺少該授權與可測試的自有影片。第三方影片可透過由權利方提供的 VTT／SRT 取得合法來源。這兩條路仍需取得真實字幕才算驗收成功。[YouTube 官方字幕下載 API](https://developers.google.com/youtube/v3/docs/captions/download)

## GitHub Actions 實測

| 類型 | 影片 ID | 觀察結果 |
|---|---|---|
| 中文財經（指定影片） | j4sU9ruzsSY | access_challenge，無字幕 |
| 英文 | iG9CE55wbtY | access_challenge，無字幕 |
| 英文長片候選 | rfscVS0vtbw | access_challenge，片長與字幕均無法從本次擷取核驗 |

三個 ID 各有獨立的執行日誌。安裝固定版本後，正常路徑仍在取得字幕前遭遇存取驗證。Actions 結果為 failure，artifact 數為 0。使用自製 VTT 另驗證繁中與英文文字、CRLF 換行、一小時以上時間碼與空字幕拒絕。自製資料僅用於解析驗證。[三片實測紀錄](https://github.com/j225372000/morning-report-pages/actions/runs/50010531958)
