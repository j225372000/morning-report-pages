"""Prepare a Notion native-block import payload from a validated knowledge note.

No network calls, secrets or workspace IDs. The connected Notion tool writes the
payload after destination lookup, authorization and duplicate/revision checks.
"""
import argparse
import json
import re
from pathlib import Path

from scripts.knowledge_notes import validate, read_json, MODES, ORIGINS, safe_url, GENERAL_DOMAINS


def literal(value):
    # Escape Markdown punctuation, including syntax that could become a block.
    return re.sub(r"([\\\x60*_{}\[\]()#+.!|>~$<\-])", r"\\\1", str(value))


def inline(value):
    return literal(value).replace("\r\n", "\n").replace("\r", "\n").replace("\n", " \\\n")


def cell(value):
    # Notion XML table cells accept native line breaks; XML escaping protects tags.
    from html import escape
    return escape(str(value), quote=False).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br />")


def link(label, url):
    if not safe_url(url):
        raise ValueError("Unsafe URL")
    return "[" + inline(label) + "](<" + url.replace("<", "%3C").replace(">", "%3E") + ">)"


def render_block(b):
    kind = b["type"]
    if kind == "paragraph":
        body = inline(b["text"])
    elif kind == "heading":
        body = "#" * min(4, b["level"] + 1) + " " + inline(b["text"])
    elif kind in ("list", "sequence"):
        values = b["steps"] if kind == "sequence" else b["items"]
        ordered = kind == "sequence" or b["ordered"]
        body = "\n".join(("1. " if ordered else "- ") + inline(v) for v in values)
    elif kind == "table":
        head = "<tr>" + "".join("<th>" + cell(v) + "</th>" for v in b["columns"]) + "</tr>"
        rows = "\n".join("<tr>" + "".join("<td>" + cell(v) + "</td>" for v in row) + "</tr>" for row in b["rows"])
        body = '<table header-row="true">\n' + head + "\n" + rows + "\n</table>"
    elif kind == "quote":
        values = [b["text"]]
        if b["translation"]:
            values.append(b["translation"])
        values.append(b["attribution"] + ("｜" + b["locator"] if b["locator"] else ""))
        body = "\n".join("> " + inline(v).replace("\n", "\n> ") for v in values)
    elif kind == "diagram":
        # Preserve node order, content and relation; Notion gets native lists
        # rather than a screenshot of the graphical website.
        names = {"flow": "流程", "timeline": "時間軸", "rings": "由內至外", "hub": "核心概念及關聯"}
        marker = "1. " if b["layout"] != "hub" else "- "
        values = []
        for i, node in enumerate(b["nodes"]):
            prefix = "核心：" if b["layout"] == "hub" and i == 0 else ""
            values.append(marker + inline(prefix + node["label"] + "：" + node["detail"]))
        body = "**" + inline(b["title"] + "（" + names[b["layout"]] + "）") + "**\n\n" + "\n".join(values) + "\n\n" + inline(b["description"])
    elif kind == "reflection_prompts":
        body = "**" + inline(b["title"]) + "**\n\n" + "\n".join("- " + inline(q) for q in b["prompts"]) + "\n\n" + inline("網站可填寫及複製；回答不儲存或同步。")
    elif kind == "link":
        body = link(b["label"], b["url"])
    else:
        raise ValueError("Unsupported block type")
    return body + "\n\n" + literal(ORIGINS[b["origin"]] + ("｜來源：" + "、".join(b["source_ids"]) if b["source_ids"] else ""))


def prepare(note, web_url=None):
    errors = validate(note)
    if errors:
        raise ValueError("; ".join(errors))
    if note["qa"]["status"] != "pass" or note["distribution"]["notion"] != "eligible" or note["note_id"].startswith("test-"):
        raise ValueError("Not eligible for Notion")
    if web_url and (not safe_url(web_url) or note["distribution"]["public_web"] != "eligible"):
        raise ValueError("Unsafe or ineligible website URL")
    props = {"標題": note["title"], "分析模式": MODES[note["mode"]].replace("一般知識筆記", "一般知識"),
             "筆記識別碼": note["note_id"], "版本": note["revision"],
             "date:日期:start": note["created_at"][:10], "date:日期:is_datetime": 0,
             "摘要": note["abstract"], "標籤": "、".join(note["tags"]),
             "Skill版本": note["skill_commit"], "查核狀態": "通過"}
    first_url = next((s["url"] for s in note["sources"] if s["url"]), None)
    if first_url:
        props["來源網址"] = first_url
    if web_url:
        props["網站網址"] = web_url
    parts = []
    if note["schema_version"] == "1.2.0":
        parts.append("主要領域：" + inline(GENERAL_DOMAINS[note["general_domain"]]))
        if note["related_domains"]:
            parts.append("相關領域：" + inline("、".join(GENERAL_DOMAINS[x] for x in note["related_domains"])))
    parts.extend(["## 摘要", inline(note["abstract"])])
    for section in note["sections"]:
        parts.append("## " + inline(section["title"]))
        if section["status"] == "complete":
            parts.extend(render_block(block) for block in section["blocks"])
        else:
            parts.append(inline(section["reason"]))
    parts.append("## 資料來源")
    for s in note["sources"]:
        title = link(s["title"], s["url"]) if s["url"] else inline(s["title"])
        values = [v for v in [s["author"], s["published_date"], s["locator"]] if v]
        parts.append(inline(s["id"]) + "｜" + title + ("｜" + "｜".join(map(inline, values)) if values else "") + "｜取得日期：" + inline(s["accessed_date"]))
    parts.append("筆記識別碼：" + inline(note["note_id"]) + "｜版本：" + str(note["revision"]) + "｜Skill：" + inline(note["skill_commit"]))
    return {"properties": props, "content": "\n\n".join(parts)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--web-url")
    args = parser.parse_args()
    print(json.dumps(prepare(read_json(args.path), args.web_url), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
