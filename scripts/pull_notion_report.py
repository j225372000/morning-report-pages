import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

EDITIONS = ("晚間更新中", "晚間正式稿", "清晨更新中", "清晨正式稿")
KIND = "morning-report-public-v1"


def request(path, payload=None):
    req = urllib.request.Request(
        "https://api.notion.com/v1/" + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["NOTION_REPORT_TOKEN"],
            "Notion-Version": "2025-09-03",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Notion {path.split('/')[0]} request failed: HTTP {exc.code}")


def blocks(page_id):
    path = f"blocks/{page_id}/children?page_size=100"
    cursor = None
    while True:
        result = request(path + (f"&start_cursor={cursor}" if cursor else ""))
        yield from result["results"]
        if not result["has_more"]:
            return
        cursor = result["next_cursor"]


def public_payload(day):
    source = os.environ["NOTION_REPORT_DATA_SOURCE"]
    result = request(f"data_sources/{source}/query", {
        "filter": {"property": "Run ID", "rich_text": {"equals": f"P001-{day}-LOCK"}},
        "page_size": 2,
    })
    pages = result["results"]
    if len(pages) > 1 or result["has_more"]:
        raise SystemExit(f"Multiple Notion LOCK pages for {day}")
    if not pages:
        return None
    approved = []
    for block in blocks(pages[0]["id"]):
        if block["type"] != "code" or block["code"]["language"] != "json":
            continue
        raw = "".join(span["plain_text"] for span in block["code"]["rich_text"])
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            if KIND in raw:
                raise SystemExit(f"Invalid approved publication JSON for {day}")
            continue
        if isinstance(payload, dict) and payload.get("kind") == KIND and payload.get("date") == str(day):
            if payload.get("approved") is True:
                approved.append(payload)
    return approved[-1] if approved else None


def edition(text):
    first = text.splitlines()[0]
    return next((i for i, label in enumerate(EDITIONS) if first.endswith("｜" + label)), 3)


def news_ids(text):
    return set(re.findall(r"^#{2,6} +N0[1-6](?![0-9])", text, re.MULTILINE))


def save_report(day, payload):
    checked = payload.get("checked_markdown")
    polished = payload.get("polished")
    if not isinstance(checked, str) or not checked.strip() or len(checked.strip().splitlines()) < 2:
        raise SystemExit(f"Approved report for {day} has no title or body")
    checked = checked.strip() + "\n"
    header = checked.splitlines()[0]
    roc_date = f"{day.year - 1911}/{day.month}/{day.day}"
    if str(day) not in header and roc_date not in header:
        raise SystemExit(f"Approved report title does not match {day}")
    if polished is not None and (
        not isinstance(polished, dict)
        or any(not isinstance(value, str) or not value.strip() or key not in checked for key, value in polished.items())
    ):
        raise SystemExit(f"Invalid polished paragraphs for {day}")

    report = Path("reports") / f"{day}.txt"
    if report.exists():
        previous = report.read_text(encoding="utf-8")
        if edition(checked) < edition(previous) or news_ids(previous) - news_ids(checked):
            print(f"{day}: skipped an older or less complete edition")
            return
    report.write_text(checked, encoding="utf-8")
    if polished:
        folder = Path("reports/polished")
        folder.mkdir(exist_ok=True)
        (folder / f"{day}.json").write_text(json.dumps(polished, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{day}: imported approved publication")


def main():
    if not os.environ.get("NOTION_REPORT_TOKEN") or not os.environ.get("NOTION_REPORT_DATA_SOURCE"):
        print("Notion import is disabled until the read-only credential and data source are configured.")
        return
    explicit = os.environ.get("REPORT_DATE")
    today = datetime.now(ZoneInfo("Asia/Taipei")).date()
    days = [date.fromisoformat(explicit)] if explicit else [today, today + timedelta(days=1)]
    for day in days:
        payload = public_payload(day)
        if payload:
            save_report(day, payload)
        else:
            print(f"{day}: no approved publication payload")


if __name__ == "__main__":
    main()
