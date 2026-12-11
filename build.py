from datetime import date
from html import escape
from pathlib import Path
import re
import sys

from markdown_it import MarkdownIt

root = Path(__file__).resolve().parent
output = Path(sys.argv[1])
markdown = MarkdownIt("commonmark", {"html": False, "breaks": True}).enable("table")
markdown.renderer.rules["table_open"] = (
    lambda *_: '<div class="table-scroll" tabindex="0" role="region" aria-label="資料表"><table>\n'
)
markdown.renderer.rules["table_close"] = lambda *_: "</table></div>\n"
reports = []
for source in sorted((root / "reports").glob("*.txt"), reverse=True):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", source.stem):
        raise ValueError(f"Invalid report filename: {source.name}")
    day = date.fromisoformat(source.stem)
    title, _, body = source.read_text(encoding="utf-8").strip().partition("\n")
    if not title.strip() or not body.strip():
        raise ValueError(f"Report requires a title and body: {source.name}")
    body = re.sub(r"<br\s*/?>", "\n", body.strip(), flags=re.IGNORECASE)
    reports.append((day, escape(title.strip()), markdown.render(body)))

template = (root / "site/index.html").read_text(encoding="utf-8")
archive = "\n".join(
    f'<li><a class="issue-link" href="#issue-{day}" data-date="{day}">'
    f'{day}<br>{title}</a></li>'
    for day, title, _ in reports
)
articles = "\n".join(
    f'<article id="issue-{day}"><time datetime="{day}">{day}</time>'
    f'<h2>{title}</h2><div class="edition">清晨正式稿</div>'
    f'<div class="copy">{body_html}</div></article>'
    for day, title, body_html in reports
)
slots = {
    "COUNT": f"共 {len(reports)} 期",
    "ARCHIVE": archive,
    "REPORT": articles or "<p>第一期早報尚未發布。</p>",
}
page = re.sub(r"<!-- (COUNT|ARCHIVE|REPORT) -->", lambda match: slots[match[1]], template)
output.mkdir(parents=True, exist_ok=True)
(output / "index.html").write_text(page, encoding="utf-8")
