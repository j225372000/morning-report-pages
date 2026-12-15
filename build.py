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


def split_economic_data(body):
    lines = body.splitlines(keepends=True)
    tokens = markdown.parse(body)
    sections = [
        (token.map[0], tokens[index + 1].content)
        for index, token in enumerate(tokens)
        if token.type == "heading_open" and token.tag in {"h1", "h2"} and token.level == 0
    ]
    news = lines[:sections[0][0]] if sections else lines
    data = []
    for index, (start, heading) in enumerate(sections):
        end = sections[index + 1][0] if index + 1 < len(sections) else len(lines)
        target = data if heading in {
            "第一級經濟數據新聞", "第一級經濟數據與央行事件", "第一級數據檢查點"
        } else news
        target.extend(lines[start:end])
    return "".join(news), "".join(data)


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
    news, data = split_economic_data(body)
    reports.append((day, escape(title), edition, markdown.render(news), markdown.render(data)))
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
    for day, title, _, _, _ in reports
)

for economic in (False, True):
    prefix = "../" if economic else ""
    section = "經濟數據" if economic else "重大新聞"
    articles = []
    for day, title, edition, news_html, data_html in reports:
        if economic:
            sibling = f'<a href="../#issue-{day}">看同日重大新聞</a>'
            body = data_html or "<p>本期尚無已刊登的經濟數據。</p>"
        else:
            sibling = f'<a href="economic-data/#issue-{day}">看同日經濟數據</a>'
            if day in features:
                sibling += f' <a href="fomc/{day}/">FOMC 報告</a>'
            body = news_html or "<p>本期尚無已刊登的重大新聞。</p>"
        articles.append(
            f'<article id="issue-{day}"><time datetime="{day}">{day}</time>'
            f'<h2>{title}</h2><div class="edition">{edition}</div>'
            f'<nav class="issue-nav" aria-label="同日頁面">{sibling}</nav>'
            f'<div class="copy">{body}</div></article>'
        )
    slots = {
        "COUNT": f"共 {len(reports)} 期",
        "ARCHIVE": archive,
        "REPORT": "\n".join(articles) or "<p>第一期早報尚未發布。</p>",
        "PREFIX": prefix,
        "SECTION": section,
        "NEWSLINK": "../" if economic else "./",
        "DATALINK": "./" if economic else "economic-data/",
        "NEWSCURRENT": "" if economic else ' aria-current="page"',
        "DATACURRENT": ' aria-current="page"' if economic else "",
    }
    destination = output / "economic-data" if economic else output
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "index.html").write_text(render_page(template, slots), encoding="utf-8")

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
