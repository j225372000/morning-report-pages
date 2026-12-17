"""Convert an authorized local audio file to the transcript interchange format."""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

from extract import timeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    model = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=2)
    pcm = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(args.audio),
         "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"],
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    if not pcm:
        raise SystemExit("No audio samples decoded")
    audio = np.frombuffer(pcm, dtype="<f4")
    segments, info = model.transcribe(audio, vad_filter=True)
    rows = []
    for segment in segments:
        text = segment.text.strip()
        start = round(segment.start * 1000)
        end = round(segment.end * 1000)
        if text and end > start:
            rows.append({"start_ms": start, "end_ms": end, "text": text})
    duration_ms = round(info.duration * 1000)
    if not rows or duration_ms <= 0:
        raise SystemExit("No timed speech recovered")

    report = {
        "schema_version": 1,
        "language": info.language,
        "track_kind": "asr",
        "duration_ms": duration_ms,
        "coverage": timeline(rows, duration_ms),
        "segments": rows,
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"language": info.language, "duration_ms": duration_ms,
                      "segments": len(rows), "coverage": report["coverage"]}))


if __name__ == "__main__":
    main()
