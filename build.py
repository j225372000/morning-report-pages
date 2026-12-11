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


def fomc_section(body):
    """Find the FOMC report and keep its subsections up to the next peer heading."""
    tokens = markdown.parse(body)
    headings = [
        (token.tag, token.map, tokens[index + 1].content.strip())
        for index, token in enumerate(tokens)
        if token.type == "heading_open" and token.level == 0
    ]
    lines = body.splitlines()
    for index, (level, (_, start), title) in enumerate(headings):
        if not re.match(r"FOMC\s*(?:專題|完整報告|會後報告|報告)", title, re.IGNORECASE):
            continue
        end = next(
            (position[0] for tag, position, _ in headings[index + 1:] if tag <= level),
            len(lines),
        )
        section = "\n".join(lines[start:end]).strip()
        if section:
            return title, section
    return None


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
    reports.append((day, escape(title.strip()), markdown.render(body)))
    feature = fomc_section(body)
    if feature:
        features[day] = feature

template = (root / "site/index.html").read_text(encoding="utf-8")
archive = "\n".join(
    f'<li><a class="issue-link" href="#issue-{day}" data-date="{day}">'
    f'{day}<br>{title}</a></li>'
    for day, title, _ in reports
)
feature_links = {
    day: f'<a class="fomc-link" href="fomc/{day}/">FOMC 報告</a>'
    for day in features
}
articles = "\n".join(
    f'<article id="issue-{day}"><time datetime="{day}">{day}</time>'
    f'<h2>{title}</h2><div class="edition">清晨正式稿{feature_links.get(day, "")}</div>'
    f'<div class="copy">{body_html}</div></article>'
    for day, title, body_html in reports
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

feature_template = (root / "site/fomc.html").read_text(encoding="utf-8")
for day, (title, body) in features.items():
    feature_dir = output / "fomc" / str(day)
    feature_dir.mkdir(parents=True, exist_ok=True)
    feature_page = render_page(feature_template, {
        "TITLE": escape(title),
        "DATE": str(day),
        "REPORT": markdown.render(body),
    })
    (feature_dir / "index.html").write_text(feature_page, encoding="utf-8")
