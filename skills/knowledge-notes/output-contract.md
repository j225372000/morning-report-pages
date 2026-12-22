# 共用筆記資料契約 v1.0.0／v1.1.0／v1.2.0

本文件適用 knowledge-notes，不適用既有早報及 FOMC 發布。內容分析不限格式；正式機器交付才須序列化為 UTF-8 JSON，符合 `output-schema.json` (JSON Schema Draft 2020-12)。不是要求使用者閱讀 JSON，也不要求 Markdown。網站 HTML、Notion 原生區塊從同一份 JSON 轉換。

## 欄位及識別
- note_id：初次產稿建立穩定識別碼（建議日期＋不重複短識別碼）；重新交付沿用，不按標題變更。revision 從 1 開始；正文或來源的實質修正才遞增，不因轉換格式或補送遞增。created_at 保留、updated_at 隨修訂更新，使用 ISO 8601 含時區。skill_commit 為本次實際讀取的 Git 提交 SHA，不使用假值。
- mode 是四種模式之一；abstract 供索引及快速閱讀，由同一主稿產生；tags 供分類。所有 section ID 按模式固定順序出現，便於渲染及檢查。完整區塊須有 blocks；不適用或證據不足用 status 與 reason 表達，不刪除區塊、不捏造內容。
- source_ids 對應 sources.id；不同來源各自記錄取得狀態、網址（若有）、日期、語言及權利狀態。url 缺失用 null；不得捏造連結。quote 記錄實際發言者、原文、譯文與可得定位。表格保持列欄對齊，sequence 保留因果順序；heading 為 section 內相對層級。
- origin 區分來源事實、講者觀點、AI 分析、自製學習例句及編輯說明。block 的文字為純文字；不要求 Markdown，亦不得將可執行 HTML、腳本當呈現指令。渲染器應轉義文字，表格、條列及引言以原生元素呈現。

## 模式區塊對照
- finance (12): summary → key_knowledge → financial_terms → key_facts → reasoning → market_implications → policy_implications → professional_application → key_takeaways → further_research → core_idea → research_insights
- fed (6): meeting_overview → policy_stance → forward_guidance → market_logic → takeaways_watchlist → key_data
- english (5): summary → vocabulary → phrases → key_takeaway → transcript（保留區塊 ID，依 SKILL.md 用原創分段摘要／有限引文及定位，不收錄完整逐字稿）
- general (3): summary → key_insights → reflection

## 一般知識圖形化擴充（v1.1.0，向後相容）
- 仍為同一 general 三區 section ID；原 v1.0.0 筆記無須改版，繼續使用既有 block。v1.1.0 及 v1.2.0 僅允許 general，新增兩種 block；不改其他模式及發布條件。
- diagram：必要欄位 type、origin、source_ids、title、description、layout、nodes。nodes 是有序陣列，每項包含 label（最多40字）及 detail（最多300字）。title 最多100字；description 最多400字，註明關係及限制。layout=flow 或 timeline 時為2至8個依序節點（timeline 的時間可放 label）；rings 為3個由內至外節點；hub 為3至7個節點（第一個核心，其餘相關概念）。不能填寫座標、任意線條、樣式、HTML/SVG/JS 或外部資產。圖形不是額外事實，來源與歸因守門不變。
- reflection_prompts：必要欄位 type、origin、source_ids、title、prompts，prompts 為1至6個不重複的純文字問題，每題最多200字；只保存問題而非使用者回答。網頁填寫僅在當前頁面本機記憶體處理，使用者可主動複製，不使用網路或儲存；Notion 原生文字列出同樣的標題及問題，無互動回答或同步。
- 以固定版型輸出可存取的圖形（不依色彩單獨傳遞語意）與文字說明、同一節點順序；Notion 以有序或無序條列呈現全部資料並明示差異。搜尋索引涵蓋圖形標題、說明、節點及反思題；不把填寫內容納入索引。僅在適合時選用新 block，不要求每筆製成圖形。
- 網站展示範例由已公開且符合原守門的筆記與專用視覺設定建立，與正式筆記路徑、版本、索引及 Notion 交付分離；不將測試稿當正式筆記。本例不授權任何未經查核的資料公開。

## 一般知識領域擴充（v1.2.0）
- 新的一般知識稿採 schema_version=1.2.0，兩個必填欄位：general_domain（單一主要領域代碼）及 related_domains（0–3 個不重複相關領域代碼）。允許值與網站標籤由 output-schema.json 的 general_domain.enum 及 x-domain-labels 定義；相關領域不得含主要領域。tags 仍為自由概念標籤。非 general 保持 v1.0.0，不得填寫領域欄位。
- v1.2.0 保留圖形化及反思 block，非必填；要求 references/general.md 固定三區標題與每個 complete 區塊的兩個 level=1 heading 順序，不適用／證據不足依既有狀態守門。舊 v1.0.0／v1.1.0 不受新標題及領域驗證限制。
- 既有正式主稿不改 revision；網站透過核定的 site/notes-domain-legacy.json 顯示舊稿分類，無對照者「待分類」。新稿以正式欄位為準，分類索引不得覆蓋。主要領域篩選與篇數不重複；相關領域為跨域連結且納入搜尋；Notion 新稿於正文轉為同名文字，不增設資料庫欄位或擅改舊頁。

## 驗證守門
1. JSON Schema：必要欄位、型別、列舉、版本、區塊數／順序、狀態、QA 一致性、來源網址格式；驗證器須啟用 date/date-time/uri format 檢查。
2. 額外語意檢查（JSON Schema 無法完整表達）：source ID 唯一、所有 source_ids 存在、事實／講者觀點／原話至少有一個實際取得內容的來源（complete 或 partial）；表格每列欄數等於 columns；updated_at 不早於 created_at；實際取得的來源至少一份；不足證據的必要區塊不得標 pass。逐項核對原文、數據、日期及推論；schema 通過不是事實查核通過。
3. 權利與隱私：distribution 是逐目的地的內容適格評估，不是發布授權或交付成功狀態。eligible 仍須經使用者授權、目的地驗收及權限確認；blocked / unreviewed 不得送出。非 pass 主稿不得標 eligible；兩端非同時 eligible 時須記載原因。完整逐字稿重製與公開發布須有適當授權；不要將私人資料或金鑰放入公開 repo。不得僅依 LLM 自填 rights 值判定已獲權利。
4. 交付版本與去重：正式主稿一份；公開可發布稿件以 knowledge-notes/<note_id>/v<revision>.json 保存，Notion 依 note_id 查找對應頁並記錄 revision；依 references/delivery.md 條件式啟用。回讀確認相同 note_id、revision、來源及正文；補送只重試失敗目的地。交付狀態、網址及錯誤另記，不回寫主稿內容。私密 Notion 稿件不得為了統一儲存而寫入公開 GitHub。
5. 語音檔獨立交付物：僅直接上傳語音檔的完整帶時間戳 ASR 逐字稿另存於私人 ChatGPT 檔案庫；不納入本 JSON 契約、網站及 Notion，未校訂及部分辨識均須標示。Podcast、YouTube、PDF、文章等只交付知識筆記。
6. fixtures/ 下為合成測試資料，禁止發布或寫入 Notion。正式儲存路徑、網站渲染器及 Notion 欄位已定義，依 references/delivery.md 執行；首筆實際成果仍待雙端驗收。

## 目前狀態
正式驗證器與 GitHub Pages 建置已接入現有 build.py 及 GitHub Actions 並完成部署。Notion 私人資料庫已建立；連接工具與轉換器依交付規則使用，首筆正式筆記寫入、公開頁面及回讀仍須實際驗收。
