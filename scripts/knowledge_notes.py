"""Validate canonical notes and build only public, approved note pages."""
from copy import deepcopy
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import urlsplit, quote
import argparse
import json
import re
import sys

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "skills/knowledge-notes/output-schema.json"
MODES = {"finance": "財經分析", "fed": "聯準會分析", "english": "英文學習", "general": "一般知識筆記"}
ORIGINS = {"source_fact": "來源事實", "speaker_view": "講者觀點", "ai_analysis": "延伸分析",
           "learning_example": "自製例句", "editorial": "編輯說明"}


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Invalid JSON constant: " + value)))


GENERAL_DOMAINS = read_json(SCHEMA)["properties"]["general_domain"]["x-domain-labels"]
DOMAIN_LABELS = {**GENERAL_DOMAINS, "unclassified": "待分類"}


def domain_info(note, legacy=None):
    """Canonical v1.2 metadata wins; old notes use only reviewed legacy metadata."""
    if note["mode"] != "general":
        return "", []
    if note["schema_version"] == "1.2.0":
        return note["general_domain"], note["related_domains"]
    value = (legacy or {}).get(note["note_id"])
    if value is None:
        return "unclassified", []
    primary, related = value["general_domain"], value["related_domains"]
    if (primary not in GENERAL_DOMAINS or not isinstance(related, list)
            or len(related) > 3 or len(set(related)) != len(related)
            or primary in related or any(x not in GENERAL_DOMAINS for x in related)):
        raise ValueError("Invalid legacy domain classification: " + note["note_id"])
    return primary, related


def safe_url(value):
    if not isinstance(value, str) or any(c.isspace() or ord(c) < 32 for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return parsed.scheme in ("http", "https") and bool(parsed.hostname) and not parsed.username and not parsed.password and "\\" not in value
    except ValueError:
        return False


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def validate(note, public=False):
    schema = read_json(SCHEMA)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(note), key=lambda e: tuple(map(str, e.absolute_path)))
    if errors:
        return [".".join(map(str, e.absolute_path)) + ": " + e.message for e in errors]
    issues = []
    if note["schema_version"] == "1.2.0":
        if note["general_domain"] in note["related_domains"]:
            issues.append("primary domain must not repeat in related domains")
        expected = (
            ("一、快速掌握", ("核心洞見", "內容概覽")),
            ("二、深入理解", ("知識解析", "延伸分析")),
            ("三、知識轉化", ("知識應用", "知識連結")),
        )
        for section, (title, headings) in zip(note["sections"], expected):
            if section["title"] != title:
                issues.append("unexpected general section title: " + section["id"])
            if section["status"] == "complete":
                actual = tuple(b["text"] for b in section["blocks"] if b["type"] == "heading" and b["level"] == 1)
                if actual != headings:
                    issues.append("missing or out-of-order general headings: " + section["id"])
    sources = {s["id"]: s for s in note["sources"]}
    if len(sources) != len(note["sources"]):
        issues.append("duplicate source ID")
    actual = {s["id"] for s in note["sources"] if s["coverage"] in ("complete", "partial")}
    if not actual:
        issues.append("no source content acquired")
    for s in note["sources"]:
        if s["url"] is not None and not safe_url(s["url"]):
            issues.append("unsafe source URL: " + s["id"])
    try:
        updated, created = timestamp(note["updated_at"]), timestamp(note["created_at"])
        if updated.tzinfo is None or created.tzinfo is None:
            issues.append("date-time must include timezone")
        elif updated < created:
            issues.append("updated_at precedes created_at")
    except (ValueError, TypeError):
        issues.append("invalid created_at or updated_at date-time")
    for section in note["sections"]:
        for b in section["blocks"]:
            ids = set(b["source_ids"])
            if ids - sources.keys():
                issues.append("unknown source ID in " + section["id"])
            if (b["origin"] in ("source_fact", "speaker_view") or b["type"] == "quote") and not ids & actual:
                issues.append("missing acquired evidence in " + section["id"])
            if b["type"] == "table" and any(len(row) != len(b["columns"]) for row in b["rows"]):
                issues.append("table column count mismatch in " + section["id"])
            if b["type"] == "link" and not safe_url(b["url"]):
                issues.append("unsafe block URL in " + section["id"])
    d = note["distribution"]
    if any(d[k] != "eligible" for k in ("public_web", "notion")) and not d["reason"]:
        issues.append("missing distribution reason")
    if public:
        if note["qa"]["status"] != "pass" or d["public_web"] != "eligible":
            issues.append("not eligible for public web")
        if note["note_id"].startswith("test-"):
            issues.append("test note is never publishable")
    return issues


def load_notes(data_dir, strict=False):
    """Reject an entire note ID when any revision is invalid; other IDs continue."""
    accepted, rejected = {}, []
    if not data_dir.exists():
        return [], []
    for folder in sorted(data_dir.iterdir()):
        if not folder.is_dir():
            continue
        revisions, failures = [], []
        for path in sorted(folder.glob("*.json")):
            try:
                note = read_json(path)
                errors = validate(note, public=True)
                if errors:
                    raise ValueError("; ".join(errors))
                if folder.name != note["note_id"] or path.name != f'v{note["revision"]}.json':
                    raise ValueError("note ID/revision does not match path")
                revisions.append(note)
            except (ValueError, OSError, UnicodeError) as exc:
                failures.append(f"{folder.name}/{path.name}: {exc}")
        if revisions:
            revisions.sort(key=lambda x: x["revision"])
            if [r["revision"] for r in revisions] != list(range(1, len(revisions) + 1)):
                failures.append(f"{folder.name}: non-contiguous revision sequence")
            if any(r["created_at"] != revisions[0]["created_at"] or r["mode"] != revisions[0]["mode"] for r in revisions):
                failures.append(f"{folder.name}: inconsistent identity metadata")
            if any(timestamp(b["updated_at"]) < timestamp(a["updated_at"]) for a, b in zip(revisions, revisions[1:])):
                failures.append(f"{folder.name}: non-monotonic revision dates")
        if failures:
            rejected.extend(failures)
        elif revisions:
            accepted[folder.name] = revisions[-1]
    if strict and rejected:
        raise ValueError("\n".join(rejected))
    return sorted(accepted.values(), key=lambda n: (timestamp(n["updated_at"]), n["note_id"]), reverse=True), rejected


def e(value):
    return escape(str(value), quote=True)


def text(value):
    return e(value).replace("\n", "<br>")


def render_diagram(b):
    """Render only fixed layouts and escaped labels; the data cannot supply markup."""
    nodes = b["nodes"]
    title = text(b["title"])
    desc = text(b["description"])
    layout = b["layout"]
    def node_card(item):
        return '<strong>' + text(item["label"]) + '</strong><span>' + text(item["detail"]) + '</span>'
    if layout in ("flow", "timeline"):
        body = '<ol class="nv-steps nv-' + layout + '">' + "".join(
            '<li class="nv-step">' + node_card(n) + '</li>' for n in nodes) + '</ol>'
    elif layout == "rings":
        # The input is ordered inner to outer. Numbered rings and a visible
        # legend retain legibility without relying on color or tiny labels.
        body = ('<div class="nv-rings-layout"><div class="nv-rings" aria-hidden="true">'
                '<div class="nv-ring nv-ring-out"><span>3</span></div>'
                '<div class="nv-ring nv-ring-mid"><span>2</span></div>'
                '<div class="nv-ring nv-ring-in"><span>1</span></div></div>'
                '<ol class="nv-ring-legend">' + "".join(
                    '<li>' + node_card(n) + '</li>' for n in nodes) + '</ol></div>')
    elif layout == "hub":
        # Center is node 0; remaining nodes are related concepts, not inferred edges.
        positions = [(17,17), (83,17), (17,83), (83,83), (50,17), (50,83)]
        lines = "".join(f'<line x1="50" y1="50" x2="{x}" y2="{y}"/>' for x,y in positions[:len(nodes)-1])
        body = ('<div class="nv-hub"><svg class="nv-hub-lines" aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">' +
                lines + '</svg><div class="nv-hub-center">' + node_card(nodes[0]) + '</div>')
        body += '<ul class="nv-hub-spokes">' + "".join('<li>' + node_card(n) + '</li>' for n in nodes[1:]) + '</ul></div>'
    else:
        raise ValueError("Unsupported diagram layout")
    return '<figure class="nv-diagram"><figcaption><strong>' + title + '</strong></figcaption>' + body + '<p class="nv-description">' + desc + '</p></figure>'


def render_reflection(b):
    fields = "".join('<label class="nv-question"><span>' + text(question) +
                     '</span><textarea rows="3" maxlength="4000" autocomplete="off" spellcheck="true" aria-label="' +
                     e(question) + '" placeholder="記錄自己的想法"></textarea></label>' for question in b["prompts"])
    return ('<div class="nv-reflection" data-reflection><h4>' + text(b["title"]) + '</h4>'
            '<p class="nv-description">僅在目前頁面處理，不會上傳、儲存或同步。離開頁面前可複製紀錄。</p>'
            + fields + '<button type="button" class="nv-copy" data-copy hidden>複製反思紀錄</button>'
            '<p class="nv-feedback" role="status" aria-live="polite"></p>'
            '<textarea class="nv-copy-fallback" aria-label="手動複製完整紀錄" rows="6" readonly hidden></textarea>'
            '<noscript><p>未啟用 JavaScript，仍可填寫與手動選取文字。</p></noscript></div>')


def render_block(b):
    kind = b["type"]
    if kind == "paragraph":
        body = "<p>" + text(b["text"]) + "</p>"
    elif kind == "heading":
        level = b["level"] + 2
        body = f"<h{level}>" + text(b["text"]) + f"</h{level}>"
    elif kind in ("list", "sequence"):
        tag = "ol" if kind == "sequence" or b["ordered"] else "ul"
        values = b["steps"] if kind == "sequence" else b["items"]
        body = f"<{tag}>" + "".join("<li>" + text(v) + "</li>" for v in values) + f"</{tag}>"
    elif kind == "table":
        body = '<div class="table-scroll" tabindex="0" role="region" aria-label="資料表"><table><thead><tr>' + "".join("<th scope=\"col\">" + text(c) + "</th>" for c in b["columns"]) + "</tr></thead><tbody>" + "".join("<tr>" + "".join("<td>" + text(c) + "</td>" for c in row) + "</tr>" for row in b["rows"]) + "</tbody></table></div>"
    elif kind == "quote":
        body = "<blockquote><p>" + text(b["text"]) + "</p>"
        if b["translation"]:
            body += "<p>" + text(b["translation"]) + "</p>"
        body += "<footer>" + text(b["attribution"]) + ("｜" + text(b["locator"]) if b["locator"] else "") + "</footer></blockquote>"
    elif kind == "diagram":
        body = render_diagram(b)
    elif kind == "reflection_prompts":
        body = render_reflection(b)
    elif kind == "link":
        if not safe_url(b["url"]):
            raise ValueError("Unsafe link")
        body = '<p><a href="' + e(b["url"]) + '">' + text(b["label"]) + "</a></p>"
    else:
        raise ValueError("Unsupported block type")
    refs = " ".join('<a href="#source-' + e(s) + '">' + e(s) + "</a>" for s in b["source_ids"])
    # Purely structural editorial headings are not substantive claims; avoid repeated provenance labels.
    if kind == "heading" and b["origin"] == "editorial" and not refs:
        return '<div class="note-block">' + body + '</div>'
    return '<div class="note-block">' + body + '<small class="status">' + ORIGINS[b["origin"]] + ("｜" + refs if refs else "") + "</small></div>"


def render_note(n, preview=False, legacy_domains=None):
    body = '<p><a href="../">返回知識筆記</a></p><p class="status">' + e(MODES[n["mode"]]) + "｜版本 " + e(n["revision"]) + "｜" + e(n["updated_at"]) + "</p>"
    primary, related = domain_info(n, legacy_domains)
    if primary:
        domain_url = '../?mode=general&amp;domain=' + e(primary)
        body += '<p class="nv-domain"><span>主要領域</span> <a href="' + domain_url + '">' + e(DOMAIN_LABELS[primary]) + '</a>'
        if related:
            body += ' <span class="nv-related">相關領域：' + "、".join(e(DOMAIN_LABELS[x]) for x in related) + '</span>'
        body += '</p>'
    if preview:
        body += '<aside class="nv-preview"><strong>圖形化展示</strong><p>以已公開的正式筆記為基礎展示新版呈現方式；這不是正式新版本，原筆記未更動。</p><a href="../' + e(n["note_id"]) + '/">查看原正式筆記</a></aside>'
    body += "<h2>摘要</h2><p>" + text(n["abstract"]) + "</p>"
    if n["tags"]:
        body += "<p>標籤：" + "、".join(map(e, n["tags"])) + "</p>"
    body += '<nav class="nv-toc" aria-label="筆記章節">' + "".join(
        '<a href="#section-' + e(section["id"]) + '">' + text(section["title"]) + '</a>' for section in n["sections"]) + '</nav>'
    for s in n["sections"]:
        body += '<section id="section-' + e(s["id"]) + '"><h2>' + text(s["title"]) + "</h2>"
        if s["status"] == "complete":
            body += "".join(render_block(b) for b in s["blocks"])
        else:
            body += "<p>" + text(s["reason"]) + "</p>"
        body += "</section>"
    body += "<h2>資料來源</h2><ul>"
    for s in n["sources"]:
        title = text(s["title"])
        if s["url"] and safe_url(s["url"]):
            title = '<a href="' + e(s["url"]) + '">' + title + "</a>"
        body += '<li id="source-' + e(s["id"]) + '">' + e(s["id"]) + "｜" + title
        for key in ("author", "published_date", "locator"):
            if s[key]:
                body += "｜" + text(s[key])
        body += "｜取得日期：" + e(s["accessed_date"]) + "</li>"
    return body + "</ul><p class=\"status\">筆記識別碼：" + e(n["note_id"]) + "｜Skill：" + e(n["skill_commit"]) + "</p>"



def archive_entry(n, legacy_domains=None):
    # Include only approved, latest public-note content in the client search index.
    values = [n["title"], n["abstract"], MODES[n["mode"]], *n["tags"]]
    primary, related = domain_info(n, legacy_domains)
    if primary:
        values.extend(DOMAIN_LABELS[x] for x in (primary, *related))
    for s in n["sections"]:
        values.append(s["title"])
        if s["reason"]:
            values.append(s["reason"])
        for b in s["blocks"]:
            for key in ("text", "translation", "attribution", "locator", "label", "url"):
                if b.get(key):
                    values.append(b[key])
            for key in ("items", "steps", "columns"):
                values.extend(b.get(key, []))
            for row in b.get("rows", []):
                values.extend(row)
            if b["type"] == "diagram":
                values.extend([b["title"], b["description"]])
                for node in b["nodes"]:
                    values.extend([node["label"], node["detail"]])
            if b["type"] == "reflection_prompts":
                values.extend([b["title"], *b["prompts"]])
    for s in n["sources"]:
        values.extend(s[k] for k in ("title", "author", "url", "locator") if s[k])
    attrs = {"data-note-id": n["note_id"], "data-mode": n["mode"], "data-domain": primary,
             "data-tags": json.dumps(n["tags"], ensure_ascii=False),
             "data-search": "\n".join(values),
             "data-created": str(timestamp(n["created_at"]).timestamp()),
             "data-updated": str(timestamp(n["updated_at"]).timestamp())}
    attributes = " ".join(f'{k}="{e(v)}"' for k, v in attrs.items())
    tags = "".join('<a class="notes-tag" href="?tag=' + e(quote(t, safe="")) + '">' + text(t) + "</a>" for t in n["tags"])
    visual = any(b["type"] in ("diagram", "reflection_prompts") for section in n["sections"] for b in section["blocks"])
    visual_label = '<span class="notes-visual">圖形化閱讀</span>' if visual else ''
    domain_label = ('<a class="notes-domain-label" href="?mode=general&amp;domain=' + e(primary) + '">' + e(DOMAIN_LABELS[primary]) + '</a>') if primary else ''
    related_label = ('<div class="notes-related">相關領域：' + "、".join(e(DOMAIN_LABELS[x]) for x in related) + '</div>') if related else ''
    return (
        '<li class="notes-card" ' + attributes + '>'
        '<div class="notes-meta"><span class="notes-mode">' + e(MODES[n["mode"]]) +
        '</span><time datetime="' + e(n["created_at"]) + '">' + e(n["created_at"][:10]) +
        '</time><span>v' + e(n["revision"]) + '</span>' + visual_label + domain_label + '</div>' 
        '<h2><a href="' + e(n["note_id"]) + '/">' + text(n["title"]) + '</a></h2>'
        '<p class="notes-abstract">' + text(n["abstract"]) + '</p>'
        '<div class="notes-tags">' + tags + '</div>' + related_label + '</li>'
    )


def render_archive(notes, preview_available=False, legacy_domains=None):
    counts = {key: sum(n["mode"] == key for n in notes) for key in MODES}
    mode_buttons = "".join(
        '<button type="button" class="notes-mode-tab" data-mode-choice="' + e(k) +
        '" aria-pressed="false"><span>' + e(label) + '</span><span class="notes-nav-count">' + str(count) + '</span></button>'
        for k, label, count in [("", "全部筆記", len(notes)), *((k, label, counts[k]) for k, label in MODES.items())])
    domain_counts = {key: 0 for key in DOMAIN_LABELS}
    for note in notes:
        primary, _ = domain_info(note, legacy_domains)
        if primary:
            domain_counts[primary] += 1
    domains = [("", "全部領域", counts["general"]), *((k, label, domain_counts[k]) for k, label in GENERAL_DOMAINS.items())]
    if domain_counts["unclassified"]:
        domains.append(("unclassified", DOMAIN_LABELS["unclassified"], domain_counts["unclassified"]))
    domain_buttons = "".join(
        '<button type="button" class="notes-domain-tab" data-domain-choice="' + e(k) + '" aria-pressed="false"><span>' +
        e(label) + '</span><span class="notes-nav-count">' + str(count) + '</span></button>'
        for k, label, count in domains)
    tags = '<option value="">全部標籤</option>' + "".join(
        '<option value="' + e(t) + '">' + text(t) + '</option>'
        for t in sorted({tag for n in notes for tag in n["tags"]}))
    entries = "".join(archive_entry(n, legacy_domains) for n in notes)
    return (
        '<p class="notes-intro">累積研究成果，從全文、分類與標籤快速查找。</p>'
        + ('<p><a class="nv-demo-link" href="_visual-preview/">查看圖形化展示：定心哲學</a></p>' if preview_available else '')
        +
        '<form id="notes-filters" class="notes-filters" hidden>'
        '<div class="notes-category-nav" role="group" aria-label="分析分類">' + mode_buttons + '</div>'
        '<div id="notes-domains" class="notes-domain-panel" hidden><h2>一般知識領域</h2>'
        '<div class="notes-domain-nav" role="group" aria-label="一般知識領域">' + domain_buttons + '</div></div>'
        '<div class="notes-search"><label for="notes-query">全文搜尋</label>'
        '<input id="notes-query" type="search" placeholder="標題、內文、專有名詞…" autocomplete="off"></div>'
        '<div><label for="notes-tag">標籤</label><select id="notes-tag">' + tags + '</select></div>'
        '<div><label for="notes-sort">排序</label><select id="notes-sort">'
        '<option value="updated-desc">最近更新</option><option value="created-desc">建立日期：新到舊</option>'
        '<option value="created-asc">建立日期：舊到新</option></select></div>'
        '<button type="reset" class="notes-reset">清除篩選</button></form>'
        '<p id="notes-count" role="status" aria-live="polite" class="notes-count">共 ' + str(len(notes)) + ' 篇筆記</p>'
        '<ol id="notes-list" class="notes-list">' + entries + '</ol>'
        '<p id="notes-empty"' + (' hidden' if notes else '') + '>目前沒有符合條件的筆記。</p>'
        '<noscript><p>未啟用 JavaScript，仍可閱讀全部筆記；搜尋與篩選需啟用 JavaScript。</p></noscript>'
    )


def make_visual_preview(notes, config):
    """Assemble a non-canonical demonstration from an eligible published note."""
    original = next((n for n in notes if n["note_id"] == config["source_note_id"]
                     and n["revision"] == config["source_revision"]), None)
    if original is None:
        return None
    result = deepcopy(original)
    result["schema_version"] = "1.1.0"
    previous = {s["id"]: s["blocks"] for s in original["sections"]}
    by_id = {s["id"]: s for s in result["sections"]}
    for item in config["sections"]:
        section = by_id[item["id"]]
        section["title"] = item["title"]
        blocks = []
        for entry in item["blocks"]:
            if "from" in entry:
                sid, index = entry["from"]
                block = deepcopy(previous[sid][index])
                if block["type"] == "heading":
                    block["level"] = 2
                blocks.append(block)
            else:
                blocks.append(deepcopy(entry))
        section["blocks"] = blocks
    errors = validate(result, public=True)
    if errors:
        raise ValueError("Invalid visual demonstration: " + "; ".join(errors))
    return result


def build_notes(root, output, render_page, render_tabs):
    notes, rejected = load_notes(root / "knowledge-notes")
    legacy_path = root / "site/notes-domain-legacy.json"
    legacy_domains = read_json(legacy_path) if legacy_path.is_file() else {}
    for failure in rejected:
        # Avoid GitHub workflow command injection and leaking raw note contents into logs.
        print("Knowledge note rejected: " + failure.split(": ", 1)[0].replace("\n", " "), file=sys.stderr)
    template = (root / "site/notes-reader.html").read_text(encoding="utf-8")
    destination = output / "knowledge-notes"
    destination.mkdir(parents=True, exist_ok=True)
    for n in notes:
        note_dir = destination / n["note_id"]
        note_dir.mkdir(exist_ok=True)
        (note_dir / "index.html").write_text(render_page(template, {
            "TITLE": e(n["title"]), "PREFIX": "../../", "TABS": render_tabs("../../", "NOTES"), "REPORT": render_note(n, legacy_domains=legacy_domains)
        }), encoding="utf-8")
    preview_config = root / "site/notes-visual-demo.json"
    demo = read_json(preview_config) if preview_config.is_file() else None
    preview = make_visual_preview(notes, demo) if demo else None
    if preview is not None:
        preview_dir = destination / "_visual-preview"
        preview_dir.mkdir(exist_ok=True)
        (preview_dir / "index.html").write_text(render_page(template, {
            "TITLE": e(preview["title"] + "｜圖形化展示"), "PREFIX": "../../",
            "TABS": render_tabs("../../", "NOTES"), "REPORT": render_note(preview, preview=True, legacy_domains=legacy_domains)
        }), encoding="utf-8")
    elif demo:
        # Previously shared demo URLs should still work after the example becomes a formal revision.
        current = next((n for n in notes if n["note_id"] == demo["source_note_id"]
                        and n["revision"] > demo["source_revision"]), None)
        if current is not None:
            preview_dir = destination / "_visual-preview"
            preview_dir.mkdir(exist_ok=True)
            target = "../" + e(current["note_id"]) + "/"
            (preview_dir / "index.html").write_text(
                '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                '<meta http-equiv="refresh" content="0; url=' + target + '">'
                '<link rel="canonical" href="' + target + '"><title>知識筆記正式版</title></head>'
                '<body><p>圖形化展示已升級為正式筆記。</p><p><a href="' + target +
                '">前往正式筆記</a></p></body></html>', encoding="utf-8")
    archive_template = (root / "site/knowledge-notes.html").read_text(encoding="utf-8")
    for asset in ("notes.css", "notes.js", "notes-reader.css", "notes-reader.js"):
        (destination / asset).write_bytes((root / "site" / asset).read_bytes())
    (destination / "index.html").write_text(render_page(archive_template, {
        "TITLE": "知識筆記", "PREFIX": "../", "TABS": render_tabs("../", "NOTES"), "REPORT": render_archive(notes, preview_available=preview is not None, legacy_domains=legacy_domains)
    }), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path, nargs="?")
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--archive", action="store_true")
    args = parser.parse_args()
    if args.archive:
        notes, errors = load_notes(args.path or ROOT / "knowledge-notes", strict=False)
    else:
        if not args.path:
            parser.error("provide a note JSON path or --archive")
        try:
            errors = validate(read_json(args.path), public=args.public)
        except (ValueError, OSError, UnicodeError) as exc:
            errors = [str(exc)]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("Knowledge note validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
