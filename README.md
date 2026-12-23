# morning-report-pages
GitHub Pages 以 GitHub Actions 作為發布來源。主分支為 `main`。

將核准公開的早報寫入 `reports/YYYY-MM-DD.txt`。檔案使用 UTF-8，第一行是標題，後面是正文，空行用來分段，正文支援 Markdown 小標、表格與連結。日期以早報標示的出版日期為準。更新同一天的檔案即可補發。

首頁顯示重大新聞與市場段落。經濟數據頁（`economic-data/`）從同一期稿件擷取二級標題 `## 第一級經濟數據與央行事件`、`## 第一級經濟數據新聞` 或 `## 第一級數據檢查點` 下的內容。待公布項目和已查核結果都可放入該段落，使用同一天的稿件更新。

查核稿保留原文、事實與公開來源；專業潤飾稿另存 `reports/polished/YYYY-MM-DD.json`（新期刊 schema_version 3）。以 N 編號組織完整文章，包含 `checked_title`、`checked_body`（原標題與原正文精確對照）、`title`、`body`（獨立重寫的專業標題與1至3個自然段落）、`omitted_numbers`（省略的原正文數字 token 陣列）。詳見 [雙版本流程](skills/morning-news-brief/references/dual-version-workflow.md)。新格式禁止同文充作潤飾，潤飾版保留必要資訊，原正文數字與省略數字須逐項對帳、不得新增或改值，原連結不變，且所有已刊 N 必須有合格對照。網站呈現潤飾標題與正文，展開可看原查核標題與正文，兩版共用原來源。舊期刊的原段落對照格式與 schema 2（全部數字須保留）仍相容。查核稿可先部署；潤飾檔缺少、失效或未涵蓋當期正文，網站僅顯示查核版。補稿保留仍與查核稿相符的已驗收獨立潤飾；只補缺及原事件變更。經濟數據、行情及其他章節沿用原主稿。

網站建置會驗證檔名和內容，並顯示日期最新的一期。建置失敗時，已部署的網站會繼續服務。可從 Actions 手動重新執行部署。

若由外部排程寫入 GitHub，請使用有該儲存庫內容寫入權限的 GitHub App 或細粒度權杖。若改由同一儲存庫的 GitHub Actions 使用預設 GITHUB_TOKEN 提交稿件，請在同一個工作流程銜接部署，因為該權杖產生的 push 不會觸發另一個工作流程。

本機先執行 `python3 -m pip install -r requirements.txt`，建置指令為 `python3 build.py _site`。


FOMC 獨立頁使用 FOMC 技能驗收的完整報告。在 `fomc-reports/YYYY-MM-DD-V2.txt` 保存 V2，首行為標題，其後為完整 Markdown。V3 另存 `fomc-reports/YYYY-MM-DD-V3.txt`，同頁依版本由新至舊排列。
