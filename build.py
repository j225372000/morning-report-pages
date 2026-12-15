from datetime import date
from html import escape
from pathlib import Path
from shutil import copyfile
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
def render_page(template, slots):
    return re.sub(r"<!-- ([A-Z]+) -->", lambda match: slots[match[1]], template)


reports = []
features = {}
for source in sorted((root / "reports").glob("*.txt"), reverse=True):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", source.stem):
        raise ValueError(f"Invalid report filename: {source.name}")
    day = date.fromisoformat(source.stem)
    title, _, body = source.read_text(encoding="utf-8").strip().partition("\n")
    if not title.strip() or not body.strip():
        raise ValueError(f"Report requires a title and body: {source.name}")
    body = re.sub(r"<br\s*/?>", "\n", body.strip(), flags=re.IGNORECASE)
    title = title.strip()
    edition = "清晨正式稿"
    for published_edition in ("晚間更新中", "晚間正式稿", "清晨更新中"):
        suffix = f"｜{published_edition}"
        if title.endswith(suffix):
            edition = published_edition
            title = title.removesuffix(suffix).strip()
            break
    if not title:
        raise ValueError(f"Report requires a title: {source.name}")
    reports.append((day, escape(title), edition, markdown.render(body)))
for source in sorted((root / "fomc-reports").glob("*.txt"), reverse=True):
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})-(V[123])", source.stem)
    if not match:
        raise ValueError(f"Invalid FOMC report filename: {source.name}")
    day, version = date.fromisoformat(match[1]), match[2]
    title, _, body = source.read_text(encoding="utf-8").strip().partition("\n")
    if not title.strip() or not body.strip():
        raise ValueError(f"FOMC report requires a title and body: {source.name}")
    features.setdefault(day, []).append((version, escape(title.strip()), markdown.render(body)))

template = (root / "site/index.html").read_text(encoding="utf-8")
archive = "\n".join(
    f'<li><a class="issue-link" href="#issue-{day}" data-date="{day}">'
    f'{day}<br>{title}</a></li>'
    for day, title, _, _ in reports
)
feature_links = {
    day: f'<a class="fomc-link" href="fomc/{day}/">FOMC 報告</a>'
    for day in features
}
articles = "\n".join(
    f'<article id="issue-{day}"><time datetime="{day}">{day}</time>'
    f'<h2>{title}</h2><div class="edition">{edition}{feature_links.get(day, "")}</div>'
    f'<div class="copy">{body_html}</div></article>'
    for day, title, edition, body_html in reports
)
slots = {
    "COUNT": f"共 {len(reports)} 期",
    "ARCHIVE": archive,
    "REPORT": articles or "<p>第一期早報尚未發布。</p>",
}
page = render_page(template, slots)
output.mkdir(parents=True, exist_ok=True)
(output / "index.html").write_text(page, encoding="utf-8")

copyfile(root / "site/styles.css", output / "styles.css")
copyfile(root / "site/beige-book-2026-11-25.html", output / "beige-book-2026-11-25.html")
for test_page in (root / "site").glob("manual-test*.html"):
    copyfile(test_page, output / test_page.name)

feature_template = (root / "site/fomc.html").read_text(encoding="utf-8")
for day, versions in features.items():
    feature_dir = output / "fomc" / str(day)
    feature_dir.mkdir(parents=True, exist_ok=True)
    feature_page = render_page(feature_template, {
        "TITLE": versions[0][1],
        "DATE": str(day),
        "REPORT": "\n".join(
            f'<section id="{version}"><h2>{version}｜{title}</h2>{body_html}</section>'
            for version, title, body_html in versions
        ),
    })
    (feature_dir / "index.html").write_text(feature_page, encoding="utf-8")
