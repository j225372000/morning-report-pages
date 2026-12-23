from collections import Counter
from datetime import date
from hashlib import sha256
from html import escape
from pathlib import Path
from shutil import copyfile
import json
import re
import sys

from markdown_it import MarkdownIt
from scripts.knowledge_notes import build_notes
from scripts.dual_version import polished_news_v2

root = Path(__file__).resolve().parent
output = Path(sys.argv[1])
stylesheet = (root / "site/styles.css").read_bytes()
stylesheet_name = f"styles-{sha256(stylesheet).hexdigest()[:12]}.css"
markdown = MarkdownIt("commonmark", {"html": False, "breaks": True}).enable("table")
markdown.renderer.rules["table_open"] = (
    lambda *_: '<div class="table-scroll" tabindex="0" role="region" aria-label="資料表"><table>\n'
)
markdown.renderer.rules["table_close"] = lambda *_: "</table></div>\n"
def render_page(template, slots):
    return re.sub(r"<!-- ([A-Z]+) -->", lambda match: (stylesheet_name if match[1] == "STYLESHEET" else slots[match[1]]), template)


def render_tabs(prefix, current):
    template = (root / "site/tabs.html").read_text(encoding="utf-8")
    return render_page(template, {
        "NEWSURL": prefix or "./",
        "DATAURL": prefix + "economic-data/",
        "FOMCURL": prefix + "fomc/",
        "NOTESURL": prefix + "knowledge-notes/",
        **{
            f"{section}CURRENT": ' aria-current="page"' if section == current else ""
            for section in ("NEWS", "DATA", "FOMC", "NOTES")
        },
    })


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


def polished_news(news, path):
    try:
        edits = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeError, json.JSONDecodeError):
        return ""
    if not isinstance(edits, dict):
        return ""
    if "schema_version" in edits:
        return polished_news_v2(news, edits, markdown)

    lines = news.splitlines(keepends=True)
    env = {}
    tokens = markdown.parse(news, env)
    groups = []
    current = None
    for index, token in enumerate(tokens):
        if token.level != 0:
            continue
        if token.type == "heading_open":
            heading = tokens[index + 1].content
            current = [] if re.match(r"^N[0-9]{2}(?![0-9])", heading) else None
            if current is not None:
                groups.append(current)
        if token.type != "paragraph_open" or current is None:
            continue
        start, end = token.map
        original = "".join(lines[start:end]).rstrip("\n")
        if re.match(r"^(?:\*\*)?(?:來源|資料來源|待補)[：:]", original):
            continue
        revised = edits.get(original)
        if not isinstance(revised, str) or not revised.strip():
            return ""
        parsed = markdown.parse(revised)
        if [part.type for part in parsed] != ["paragraph_open", "inline", "paragraph_close"]:
            return ""
        if Counter(re.findall(r"[0-9][0-9,.]*", original)) != Counter(re.findall(r"[0-9][0-9,.]*", revised)):
            return ""
        original_links = [part.attrGet("href") for part in tokens[index + 1].children if part.type == "link_open"]
        revised_links = [part.attrGet("href") for part in parsed[1].children if part.type == "link_open"]
        if original_links != revised_links:
            return ""
        current.append((index, parsed))

    if not any(groups):
        return ""

    def render(parts):
        return markdown.renderer.render(parts, markdown.options, env)

    html = []
    cursor = 0
    for group in filter(None, groups):
        start = group[0][0]
        html.extend((render(tokens[cursor:start]), "<p><strong>潤飾版</strong></p>"))
        cursor = start
        checked = []
        for index, revised in group:
            html.extend((render(tokens[cursor:index]), render(revised)))
            cursor = index + 3
            checked.append(render(tokens[index:cursor]))
        html.extend(("<details><summary>查核版</summary>", *checked, "</details>\n"))
    html.append(render(tokens[cursor:]))
    return "".join(html)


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
    polished = polished_news(news, source.parent / "polished" / f"{day}.json")
    reports.append((day, escape(title), edition, markdown.render(news), markdown.render(data), polished))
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
    for day, title, _, _, _, _ in reports
)

for economic in (False, True):
    prefix = "../" if economic else ""
    section = "經濟數據" if economic else "早報新聞"
    articles = []
    for day, title, edition, news_html, data_html, polished in reports:
        if economic:
            sibling = ""
            content = f'<div class="copy">{data_html or "<p>本期尚無已刊登的經濟數據。</p>"}</div>'
        else:
            sibling = (
                f'<nav class="issue-nav" aria-label="同日報告"><a href="fomc/{day}/">FOMC 報告</a></nav>'
                if day in features else ""
            )
            original = news_html or "<p>本期尚無已刊登的重大新聞。</p>"
            if polished:
                content = f'<div class="copy">{polished}</div>'
            else:
                content = f'<div class="copy"><h3>查核版</h3>{original}</div>'
        articles.append(
            f'<article id="issue-{day}"><time datetime="{day}">{day}</time>'
            f'<h2>{title}</h2><div class="edition">{edition}</div>'
            f'{sibling}'
            f'{content}</article>'
        )
    slots = {
        "COUNT": f"共 {len(reports)} 期",
        "ARCHIVE": archive,
        "REPORT": "\n".join(articles) or "<p>第一期早報尚未發布。</p>",
        "PREFIX": prefix,
        "SECTION": section,
        "TABS": render_tabs(prefix, "DATA" if economic else "NEWS"),
    }
    destination = output / "economic-data" if economic else output
    destination.mkdir(parents=True, exist_ok=True)
    if economic:
        # The two entry URLs share the same tab panels and archive logic.
        panel = (root / "site/economic-calendar.html").read_text(encoding="utf-8")
        css, separator, panel = panel.partition("<!-- PANELS -->")
        if not separator:
            raise ValueError("Missing economic data tab panels")
        economic_template = template.replace("</head>", css + "</head>").replace(
            '<div class="brief-columns">', panel + '<div class="brief-columns" role="tabpanel" id="brief-panel" aria-labelledby="brief-tab" <!-- BRIEFHIDDEN -->>'
        )
        for entry, selected, base in ((destination, "brief", "../"),
                                      (destination / "calendar", "calendar", "../../")):
            entry.mkdir(parents=True, exist_ok=True)
            data_slots = dict(slots, PREFIX=base, TABS=render_tabs(base, "DATA"),
                              DEFAULT=selected, BRIEFHIDDEN="hidden" if selected == "calendar" else "",
                              CALHIDDEN="hidden" if selected == "brief" else "")
            (entry / "index.html").write_text(render_page(economic_template, data_slots), encoding="utf-8")
    else:
        (destination / "index.html").write_text(render_page(template, slots), encoding="utf-8")

(output / stylesheet_name).write_bytes(stylesheet)
(output / "styles.css").write_bytes(stylesheet)
copyfile(root / "site/beige-book-2026-11-25.html", output / "beige-book-2026-11-25.html")
for test_page in (root / "site").glob("manual-test*.html"):
    copyfile(test_page, output / test_page.name)

fomc_root = output / "fomc"
fomc_root.mkdir(exist_ok=True)
feature_template = (root / "site/fomc.html").read_text(encoding="utf-8")
feature_entries = [(day, versions[0][1], f"{day}/") for day, versions in features.items()]
if (root / "site/beige-book-2026-11-25.html").is_file():
    feature_entries.append((date(2026, 11, 25), "聯準會褐皮書", "../beige-book-2026-11-25.html"))
for source in sorted((root / "fomc-reports/beige-book").glob("*.txt"), reverse=True):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", source.stem):
        raise ValueError(f"Invalid Beige Book filename: {source.name}")
    day = date.fromisoformat(source.stem)
    title, _, body = source.read_text(encoding="utf-8").strip().partition("\n")
    if not title.strip() or not body.strip():
        raise ValueError(f"Beige Book report requires a title and body: {source.name}")
    title = escape(title.strip())
    url = f"beige-book/{day}/"
    feature_entries.append((day, title, url))
    report_dir = fomc_root / url
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "index.html").write_text(render_page(feature_template, {
        "TITLE": title,
        "PREFIX": "../../../",
        "TABS": render_tabs("../../../", "FOMC"),
        "REPORT": f'<time datetime="{day}">{day}</time>' + markdown.render(body),
    }), encoding="utf-8")
feature_archive = "\n".join(
    f'<li><a href="{url}"><time datetime="{day}">{day}</time><span>{title}</span></a></li>'
    for day, title, url in sorted(feature_entries, reverse=True)
)
(fomc_root / "index.html").write_text(render_page(feature_template, {
    "TITLE": "FOMC",
    "PREFIX": "../",
    "TABS": render_tabs("../", "FOMC"),
    "REPORT": (
        '<h2>歷次報告</h2>'
        + (f'<ol class="feature-list">{feature_archive}</ol>' if feature_archive else '<p>尚無報告。</p>')
    ),
}), encoding="utf-8")
for day, versions in features.items():
    feature_dir = output / "fomc" / str(day)
    feature_dir.mkdir(parents=True, exist_ok=True)
    feature_page = render_page(feature_template, {
        "TITLE": versions[0][1],
        "PREFIX": "../../",
        "TABS": render_tabs("../../", "FOMC"),
        "REPORT": f'<time datetime="{day}">{day}</time>' + "\n".join(
            f'<section id="{version}"><h2>{version}｜{title}</h2>{body_html}</section>'
            for version, title, body_html in versions
        ),
    })
    (feature_dir / "index.html").write_text(feature_page, encoding="utf-8")

build_notes(root, output, render_page, render_tabs)
