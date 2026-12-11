from datetime import date
from html import escape
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parent
output = Path(sys.argv[1])
reports = {}
for source in sorted((root / "reports").glob("*.txt")):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", source.stem):
        raise ValueError(f"Invalid report filename: {source.name}")
    day = date.fromisoformat(source.stem)
    title, _, body = source.read_text(encoding="utf-8").strip().partition("\n")
    if not title.strip() or not body.strip():
        raise ValueError(f"Report requires a title and body: {source.name}")
    paragraphs = "\n".join(
        f"<p>{escape(paragraph.strip())}</p>"
        for paragraph in re.split(r"\n\s*\n", body.strip())
    )
    reports[day] = (
        f'<time datetime="{day}">{day}</time>\n'
        f"<article><h2>{escape(title)}</h2>\n{paragraphs}</article>"
    )

template = (root / "site/index.html").read_text(encoding="utf-8")
output.mkdir(parents=True, exist_ok=True)
latest = reports[max(reports)] if reports else "<p>第一期早報尚未發布。</p>"
(output / "index.html").write_text(
    template.replace("<!-- REPORT -->", latest), encoding="utf-8"
)
