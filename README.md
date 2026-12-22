# morning-report-pages
GitHub Pages 以 GitHub Actions 作為發布來源。主分支為 `main`。

將核准公開的早報寫入 `reports/YYYY-MM-DD.txt`。檔案使用 UTF-8，第一行是標題，後面是正文，空行用來分段，正文支援 Markdown 小標、表格與連結。日期以早報標示的出版日期為準。更新同一天的檔案即可補發。

首頁顯示重大新聞與市場段落。經濟數據頁（`economic-data/`）從同一期稿件擷取二級標題 `## 第一級經濟數據與央行事件`、`## 第一級經濟數據新聞` 或 `## 第一級數據檢查點` 下的內容。待公布項目和已查核結果都可放入該段落，使用同一天的稿件更新。

潤飾稿另存為 `reports/polished/YYYY-MM-DD.json`。JSON 物件以查核版 N 編號新聞的原始 Markdown 正文段落為鍵，對應正式 Writer v2.0 已撰寫並 QA 通過的段落，必要時只做不改事實的保守校對；無需更動時使用同一文字，不刻意換字。標題、段落重整及市場摘要皆在正式主稿撰寫階段完成，並以正式主稿為唯一交付正文。原有已驗收段落對照不回溯改寫。鍵須逐字從已提交的查核版複製。所有當期可潤飾的正文段落都須有對應值，並保留數字及連結。補發只更新新增或變更的段落，沿用仍與查核稿相符的內容。原稿可先部署，潤飾檔缺少、失效或未涵蓋當期正文時，網站顯示查核版。

網站建置會驗證檔名和內容，並顯示日期最新的一期。建置失敗時，已部署的網站會繼續服務。可從 Actions 手動重新執行部署。

若由外部排程寫入 GitHub，請使用有該儲存庫內容寫入權限的 GitHub App 或細粒度權杖。若改由同一儲存庫的 GitHub Actions 使用預設 GITHUB_TOKEN 提交稿件，請在同一個工作流程銜接部署，因為該權杖產生的 push 不會觸發另一個工作流程。

本機先執行 `python3 -m pip install -r requirements.txt`，建置指令為 `python3 build.py _site`。


FOMC 獨立頁使用 FOMC 技能驗收的完整報告。在 `fomc-reports/YYYY-MM-DD-V2.txt` 保存 V2，首行為標題，其後為完整 Markdown。V3 另存 `fomc-reports/YYYY-MM-DD-V3.txt`，同頁依版本由新至舊排列。
