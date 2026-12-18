import os
import tempfile
import unittest
from pathlib import Path
from scripts.knowledge_notes_audio import (
    AudioError, check_input, private_destination, save_private, summarize_timeline
)

class AudioGuards(unittest.TestCase):
    def test_input_and_output(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.MP3"
            p.write_bytes(b"test")
            self.assertEqual(check_input(p), p)
            self.assertRaises(AudioError, check_input, Path(d) / "test.zip")
            self.assertRaises(AudioError, check_input, Path(d) / "missing.wav")
            out = private_destination(Path(d) / "result.json")
            save_private(out, {"segments": []})
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            self.assertRaises(AudioError, private_destination, out)
            os.chmod(d, 0o755)
            self.assertRaises(AudioError, private_destination, Path(d) / "other.json")
    def test_overlap_gaps(self):
        rows, cov = summarize_timeline([
            {"start_ms": 100, "end_ms": 500, "text": "a"},
            {"start_ms": 400, "end_ms": 900, "text": "b"},
            {"start_ms": 1000, "end_ms": 1200, "text": "c"}], 2000)
        self.assertEqual(cov["captioned_ms"], 1000)
        self.assertEqual(cov["longest_internal_gap_ms"], 100)
        self.assertEqual(cov["coverage_percent"], 50)
    def test_reject_bad_timeline(self):
        self.assertRaises(AudioError, summarize_timeline, [], 1000)
        self.assertRaises(AudioError, summarize_timeline,
                          [{"start_ms": 0, "end_ms": 1001, "text": "x"}], 1000)
        self.assertRaises(AudioError, summarize_timeline,
                          [{"start_ms": 0, "end_ms": 100, "text": " "}], 1000)

if __name__ == "__main__":
    unittest.main()
