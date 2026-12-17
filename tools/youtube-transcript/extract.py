"""Fetch existing YouTube captions without downloads or authentication workarounds."""
import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CUE = re.compile(r"(?m)^((?:\d+:)?\d{2}:\d{2}\.\d{3}) --> ((?:\d+:)?\d{2}:\d{2}\.\d{3}).*\n")
ERRORS = (
    (r"sign in|captcha|not a bot|unusual traffic|po token", "access_challenge"),
    (r"429|too many requests", "rate_limited"),
    (r"403|forbidden", "access_denied"),
    (r"unavailable|private video", "video_unavailable"),
    (r"no module named|unrecognized arguments", "dependency_error"),
)


def ytdlp(video, args):
    result = subprocess.run(
        [sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist",
         "--skip-download", "--no-cache-dir", "--js-runtimes", "node",
         "--extractor-retries", "0", "--retries", "0", "--socket-timeout", "20",
         *args, video], capture_output=True, text=True, timeout=110, check=False
    )
    if result.returncode:
        category = next((label for pattern, label in ERRORS if re.search(
            pattern, result.stderr, re.I)), "extractor_error")
        raise ValueError(category)
    return result.stdout


def ms(stamp):
    clock, fraction = stamp.split(".")
    total = 0
    for part in clock.split(":"):
        total = total * 60 + int(part)
    return total * 1000 + int(fraction)


def parse_vtt(raw):
    if not raw.lstrip("\ufeff").startswith("WEBVTT"):
        raise ValueError("invalid_vtt")
    rows = []
    for block in re.split(r"\r?\n[ \t]*\r?\n", raw):
        cue = CUE.search(block)
        if not cue:
            continue
        start, end = (ms(value) for value in cue.groups())
        text = " ".join(html.unescape(re.sub(r"<[^>]*>", "", block[cue.end():])).split())
        if text and end > start:
            rows.append({"start_ms": start, "end_ms": end, "text": text})
    rows.sort(key=lambda item: (item["start_ms"], item["end_ms"]))
    if not rows:
        raise ValueError("no_valid_caption_segments")
    return rows


def timeline(rows, duration_ms):
    start = rows[0]["start_ms"]
    end = cursor = start
    covered = gap = 0
    for row in rows:
        first, last = row["start_ms"], row["end_ms"]
        gap = max(gap, first - cursor)
        covered += max(0, last - max(cursor, first))
        cursor = max(cursor, last)
        end = max(end, last)
    return {"first_ms": start, "last_ms": end, "captioned_ms": covered,
            "longest_internal_gap_ms": gap,
            "end_fraction": round(end / duration_ms, 4) if duration_ms else None}


def fetch(video_id, languages, min_duration):
    url = "https://www.youtube.com/watch?v=" + video_id
    info = json.loads(ytdlp(url, ["--dump-single-json", "--extractor-args", "youtube:skip=translated_subs"]))
    duration_ms = round(float(info.get("duration") or 0) * 1000)
    if duration_ms < min_duration * 1000:
        raise ValueError("duration_not_verified")
    track = next(((key, lang) for preferred in languages
                  for key in ("subtitles", "automatic_captions")
                  for lang, formats in (info.get(key) or {}).items()
                  if (lang == preferred or lang.startswith(preferred + "-"))
                  and any(item.get("ext") == "vtt" for item in formats)), None)
    if track is None:
        raise ValueError("requested_caption_language_unavailable")
    key, language = track
    with tempfile.TemporaryDirectory() as temp:
        ytdlp(url, ["--write-subs" if key == "subtitles" else "--write-auto-subs",
                    "--sub-langs", "^" + re.escape(language) + "$", "--sub-format", "vtt",
                    "--extractor-args", "youtube:skip=translated_subs",
                    "-o", str(Path(temp) / "captions.%(ext)s")])
        files = list(Path(temp).glob("*.vtt"))
        if len(files) != 1:
            raise ValueError("caption_file_missing_or_ambiguous")
        rows = parse_vtt(files[0].read_text(encoding="utf-8-sig"))
    return {"schema_version": 1, "video_id": video_id, "source_url": url,
            "language": language, "track_kind": "manual" if key == "subtitles" else "auto",
            "duration_ms": duration_ms, "coverage": timeline(rows, duration_ms),
            "segments": rows}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("video_id")
    cli.add_argument("--languages", required=True)
    cli.add_argument("--min-duration", type=int, default=1)
    cli.add_argument("--private-output", type=Path)
    args = cli.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", args.video_id):
        cli.error("Expected an 11-character YouTube video ID")
    try:
        report = fetch(args.video_id, args.languages.split(","), args.min_duration)
    except (ValueError, subprocess.TimeoutExpired) as exc:
        reason = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else str(exc)
        print(json.dumps({"video_id": args.video_id, "status": "failed", "reason": reason}))
        return 1
    rows = report["segments"]
    coverage = report["coverage"]
    duration = report["duration_ms"]
    adequate = (len(rows) >= 3 and coverage["end_fraction"] >= .8
                and coverage["first_ms"] <= max(60000, duration * .1)
                and coverage["longest_internal_gap_ms"] <= max(90000, duration * .2))
    print(json.dumps({**{key: value for key, value in report.items() if key != "segments"},
                      "segment_count": len(rows), "characters": sum(len(row["text"]) for row in rows),
                      "status": "obtained" if adequate else "insufficient_coverage"}))
    if adequate and args.private_output:
        args.private_output.write_text(json.dumps(report, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if adequate else 1


if __name__ == "__main__":
    sys.exit(main())
