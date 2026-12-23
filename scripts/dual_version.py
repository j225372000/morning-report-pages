from collections import Counter
from html import escape
import re


def polished_news_v2(news, payload, markdown):
    """Render schema 2 (exact numbers) or schema 3 (explicit, verified omissions)."""
    if not isinstance(payload, dict) or set(payload) != {"schema_version", "articles"}:
        return ""
    version = payload["schema_version"]
    if type(version) is not int or version not in (2, 3):
        return ""
    articles = payload["articles"]
    if not isinstance(articles, dict):
        return ""
    env = {}
    tokens = markdown.parse(news, env)
    lines = news.splitlines(keepends=True)
    groups = []
    current = None
    seen = set()
    for index, token in enumerate(tokens):
        if token.level != 0:
            continue
        if token.type == "heading_open":
            heading = tokens[index + 1].content
            match = re.match(r"^(N[0-9]{2})｜(.+)$", heading)
            current = None
            if match:
                article_id = match[1]
                if article_id in seen:
                    return ""
                seen.add(article_id)
                current = {"id": article_id, "heading": heading, "start": index,
                           "body": [], "source_started": False}
                groups.append(current)
            continue
        if current is None or token.type != "paragraph_open":
            continue
        start, end = token.map
        original = "".join(lines[start:end]).rstrip("\n")
        if re.match(r"^(?:\*\*)?(?:來源|資料來源|待補)[：:]", original):
            current["source_started"] = True
            continue
        if current["source_started"]:
            return ""
        current["body"].append((index, original))
    groups = [group for group in groups if group["body"]]
    if not groups or set(articles) != {group["id"] for group in groups}:
        return ""

    def digits(value):
        pattern = r"[0-9][0-9,.]*" if version == 2 else r"[0-9]+(?:[,.][0-9]+)*"
        return Counter(re.findall(pattern, value))

    def normalized(value):
        return re.sub(r"[\W_]+", "", value)

    def links(parts):
        return [child.attrGet("href") for part in parts if part.type == "inline"
                for child in (part.children or []) if child.type == "link_open"]

    def render(parts):
        return markdown.renderer.render(parts, markdown.options, env)

    html = []
    cursor = 0
    for group in groups:
        article = articles[group["id"]]
        required = {"checked_title", "checked_body", "title", "body"}
        keys = required | ({"omitted_numbers"} if version == 3 else set())
        if not isinstance(article, dict) or set(article) != keys:
            return ""
        if not all(isinstance(article[key], str) and article[key].strip() for key in required):
            return ""
        body = group["body"]
        first, last = body[0][0], body[-1][0] + 3
        if first != group["start"] + 3 or [index for index, _ in body] != list(range(first, last, 3)):
            return ""
        original = "\n\n".join(value for _, value in body)
        if article["checked_title"] != group["heading"] or article["checked_body"] != original:
            return ""
        title, revised = article["title"].strip(), article["body"].strip()
        if "\n" in title or "\r" in title or re.match(r"^N[0-9]{2}｜", title):
            return ""
        if normalized(original) == normalized(revised):
            return ""
        parsed = markdown.parse(revised)
        types = [part.type for part in parsed]
        if types not in [["paragraph_open", "inline", "paragraph_close"] * n for n in (1, 2, 3)]:
            return ""
        before, after = digits(original), digits(revised)
        if links(tokens[first:last]) != links(parsed):
            return ""
        if version == 2:
            if before != after:
                return ""
        else:
            omitted = article["omitted_numbers"]
            if not isinstance(omitted, list) or not all(
                isinstance(item, str) and re.fullmatch(r"[0-9]+(?:[,.][0-9]+)*", item)
                for item in omitted
            ):
                return ""
            # Required exact accounting: no introduced, altered or silently omitted numeric token.
            # The editorial QA must separately verify meaning, units, comparisons and necessity.
            if after + Counter(omitted) != before:
                return ""
        if digits(title) - digits(group["heading"][4:] + " " + original):
            return ""
        # Source lines and every other section stay exactly as in the checked Markdown.
        tag = tokens[group["start"]].tag
        html.extend((render(tokens[cursor:group["start"]]),
                     f'<{tag}>{escape(group["id"] + "｜" + title)}</{tag}>\n',
                     "<p><strong>潤飾版</strong></p>", render(parsed),
                     "<details><summary>查核版</summary>",
                     f'<p><strong>{escape(group["heading"])}</strong></p>',
                     render(tokens[first:last]), "</details>\n"))
        cursor = last
    html.append(render(tokens[cursor:]))
    return "".join(html)
