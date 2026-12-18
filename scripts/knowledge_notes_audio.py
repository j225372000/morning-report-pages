"""Private, local-file ASR for uploaded audio in the requester cloud workspace.

No audio/transcript is sent to an external API, Git, or Notion by this script.
Prepare public model weights separately, then run inference in offline mode.
Only a private, newly created JSON file contains recognized text.
"""
import argparse
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import sys

SUPPORTED_SUFFIXES = {".mp3", ".m4a", ".wav", ".flac", ".ogg", ".opus", ".aac"}
FORMATS = "mp3,mov,wav,flac,ogg,aac"
LIMIT_BYTES = 210_000_000
LIMIT_SECONDS = 7200
SAMPLE_RATE = 16000
MODEL_ID = "base"
PROBE_TIMEOUT = 30
DECODE_TIMEOUT = 180


class AudioError(Exception):
    """Safe, non-content-bearing error."""


def check_input(path):
    p = Path(path)
    if p.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise AudioError("unsupported_audio_type")
    try:
        p = p.resolve(strict=True)
        s = p.stat()
    except OSError:
        raise AudioError("audio_file_unavailable") from None
    if not stat.S_ISREG(s.st_mode) or not 0 < s.st_size <= LIMIT_BYTES:
        raise AudioError("audio_file_invalid_or_too_large")
    return p


def private_destination(path):
    p = Path(path)
    try:
        parent = p.parent.resolve(strict=True)
        mode = parent.stat().st_mode
    except OSError:
        raise AudioError("private_output_directory_required") from None
    if not stat.S_ISDIR(mode) or stat.S_IMODE(mode) & 0o077:
        raise AudioError("private_output_directory_required")
    if p.suffix.lower() != ".json":
        raise AudioError("output_must_be_json")
    p = parent / p.name
    if p.exists() or p.is_symlink():
        raise AudioError("output_already_exists")
    return p


def probe(path):
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
             "-format_whitelist", FORMATS, "-show_entries",
             "stream=codec_type:format=duration",
             "-of", "json", str(path)],
            check=True, capture_output=True, timeout=PROBE_TIMEOUT,
        )
        data = json.loads(r.stdout)
        duration = float(data["format"]["duration"])
        if not any(s["codec_type"] == "audio" for s in data["streams"]):
            raise AudioError("no_audio_stream")
    except AudioError:
        raise
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        raise AudioError("audio_probe_failed") from None
    if not math.isfinite(duration) or not 0 < duration <= LIMIT_SECONDS:
        raise AudioError("audio_duration_invalid_or_too_long")
    return duration


def decode(path, expected_duration):
    import numpy as np
    try:
        proc = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error",
             "-protocol_whitelist", "file,pipe", "-format_whitelist", FORMATS,
             "-i", str(path), "-map", "0:a:0", "-vn", "-ac", "1", "-ar",
             str(SAMPLE_RATE), "-t", str(LIMIT_SECONDS), "-f", "f32le", "pipe:1"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=True, timeout=DECODE_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        raise AudioError("audio_decode_failed") from None
    pcm = np.frombuffer(proc.stdout, dtype="<f4")
    actual = len(pcm) / SAMPLE_RATE
    if not 0 < actual <= LIMIT_SECONDS or abs(actual - expected_duration) > 5:
        raise AudioError("decoded_audio_duration_mismatch")
    return pcm


def summarize_timeline(rows, duration_ms):
    if not rows or duration_ms <= 0:
        raise AudioError("no_timed_speech_recovered")
    measured = sorted(rows, key=lambda r: (r["start_ms"], r["end_ms"]))
    first = cursor = measured[0]["start_ms"]
    covered = gap = 0
    for row in measured:
        start, end = row["start_ms"], row["end_ms"]
        if not (0 <= start < end <= duration_ms) or not row["text"].strip():
            raise AudioError("invalid_timed_segment")
        gap = max(gap, start - cursor)
        covered += max(0, end - max(start, cursor))
        cursor = max(cursor, end)
    coverage = {"first_ms": first, "last_ms": cursor, "captioned_ms": covered,
                "longest_internal_gap_ms": gap,
                "end_fraction": round(cursor / duration_ms, 4),
                "coverage_percent": round(100 * covered / duration_ms, 2)}
    return measured, coverage


def save_private(path, obj):
    # O_EXCL prevents overwrite and symlink following; directory is private.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
            f.write("\n")
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def prepare_model(cache):
    # Public weights only: no uploaded recording or credential is required.
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    from faster_whisper import WhisperModel
    WhisperModel(MODEL_ID, device="cpu", compute_type="int8", cpu_threads=2,
                 download_root=str(cache))
    print(json.dumps({"status": "model_ready", "model": MODEL_ID}))


def transcribe(input_path, output_path, cache, language=None):
    src = check_input(input_path)
    dest = private_destination(output_path)
    duration = probe(src)
    # Require cached public model; audio analysis itself runs offline.
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    from faster_whisper import WhisperModel
    model = WhisperModel(MODEL_ID, device="cpu", compute_type="int8", cpu_threads=2,
                         download_root=str(cache), local_files_only=True)
    pcm = decode(src, duration)
    duration_ms = round(len(pcm) * 1000 / SAMPLE_RATE)
    segments, info = model.transcribe(pcm, language=language, vad_filter=True)
    rows = []
    for seg in segments:
        start = max(0, round(seg.start * 1000))
        end = min(duration_ms, round(seg.end * 1000))
        text = seg.text.strip()
        if text and start < end:
            rows.append({"start_ms": start, "end_ms": end, "text": text})
    rows, coverage = summarize_timeline(rows, duration_ms)
    coverage_ok = coverage["captioned_ms"] >= duration_ms * .6 and coverage["end_fraction"] >= .9
    report = {"schema_version": 1, "language": info.language, "track_kind": "asr",
              "duration_ms": duration_ms, "coverage": coverage,
              "coverage_gate": "pass" if coverage_ok else "partial",
              "segments": rows}
    save_private(dest, report)
    # Do not print recognized text, local input path, or other private metadata.
    print(json.dumps({"status": "transcribed", "language": info.language,
                      "duration_ms": duration_ms, "segments": len(rows),
                      "coverage_percent": coverage["coverage_percent"],
                      "coverage_gate": report["coverage_gate"]}))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmds = cli.add_subparsers(dest="command", required=True)
    prep = cmds.add_parser("prepare-model")
    prep.add_argument("--cache", type=Path, required=True)
    run = cmds.add_parser("transcribe")
    run.add_argument("--input", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--cache", type=Path, required=True)
    run.add_argument("--language", help="Optional verified ISO language, e.g. zh")
    args = cli.parse_args()
    try:
        if args.command == "prepare-model":
            prepare_model(args.cache)
        else:
            transcribe(args.input, args.output, args.cache, args.language)
    except AudioError as e:
        print(json.dumps({"status": "blocked", "reason": str(e)}), file=sys.stderr)
        return 2
    except Exception:
        print(json.dumps({"status": "blocked", "reason": "runtime_or_model_error"}),
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
