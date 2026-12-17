"""Free subtitle availability smoke test; no video or subtitle text is exported."""
import json, re, subprocess, tempfile, sys
from pathlib import Path

VIDEO = "https://www.youtube.com/watch?v=j4sU9ruzsSY"
def run(args):
    return subprocess.run([sys.executable, "-m", "yt_dlp", "--no-playlist", "--skip-download",
        "--no-cache-dir", "--js-runtimes", "node", "--retries", "0", "--extractor-retries", "0",
        *args, VIDEO], capture_output=True, text=True, timeout=90)
def diagnose(s):
    s=s.lower()
    if "429" in s: return "rate_limited"
    if "sign in" in s or "bot" in s: return "access_challenge"
    if "403" in s: return "access_denied"
    if "unavailable" in s or "private" in s: return "unavailable"
    return "extractor_error"

report={"video_id":"j4sU9ruzsSY","metadata":"not_checked","subtitle":"not_checked",
        "caption_content_exported":False,"synthetic_handoff":"本段為自製測試文字，非影片內容。"}
try:
    result=run(["--dump-single-json","--extractor-args","youtube:skip=translated_subs"])
    if result.returncode:
        report["metadata"]=diagnose(result.stderr)
    else:
        info=json.loads(result.stdout)
        report.update(metadata="success",duration_seconds=info.get("duration"),live_status=info.get("live_status"))
        preferred=["zh-Hant","zh-TW","zh","zh-Hans","en"]
        tracks=[(kind,lang) for kind,key in [("manual","subtitles"),("auto","automatic_captions")]
                for lang in preferred if lang in (info.get(key) or {})]
        if not tracks:
            report["subtitle"]="no_preferred_caption"
        else:
            kind,lang=tracks[0]
            report.update(caption_kind=kind,language=lang)
            with tempfile.TemporaryDirectory() as tmp:
                r=run(["--write-subs" if kind=="manual" else "--write-auto-subs",
                       "--sub-langs","^"+re.escape(lang)+"$","--sub-format","vtt",
                       "--extractor-args","youtube:skip=translated_subs",
                       "-o",str(Path(tmp)/"caption.%(ext)s")])
                files=list(Path(tmp).glob("*.vtt"))
                if r.returncode:
                    report["subtitle"]=diagnose(r.stderr)
                elif not files:
                    report["subtitle"]="no_caption_file"
                else:
                    raw=files[0].read_text(encoding="utf-8-sig")
                    cues=re.findall(r"(?m)^(\d{2}:\d{2}(?::\d{2})?\.\d{3})\s+-->\s+(\d{2}:\d{2}(?::\d{2})?\.\d{3})",raw)
                    def seconds(t):
                        total=0
                        for part in t.split(":"):total=60*total+float(part)
                        return total
                    report.update(subtitle="success" if cues else "invalid_vtt",bytes=len(raw.encode()),cue_count=len(cues))
                    if cues:
                        report.update(first_cue_seconds=seconds(cues[0][0]),last_cue_seconds=seconds(cues[-1][1]))
except subprocess.TimeoutExpired:
    report["subtitle"]="timeout"
except Exception as exc:
    report["subtitle"]="error"
    report["error_type"]=type(exc).__name__
out=Path("smoke-output")
out.mkdir(exist_ok=True)
(out/"diagnostic.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False))
