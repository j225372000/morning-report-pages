import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.knowledge_notes import ROOT, validate, load_notes, render_note, read_json


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.fixture = read_json(ROOT / "skills/knowledge-notes/fixtures/general.example.json")

    def candidate(self):
        # Test-only synthetic payload; never write to the repository.
        n = copy.deepcopy(self.fixture)
        n["note_id"] = "synthetic-in-memory"
        n["distribution"] = {"public_web": "eligible", "notion": "eligible", "reason": None}
        return n

    def test_fixture_valid_not_public(self):
        self.assertEqual(validate(self.fixture), [])
        self.assertTrue(validate(self.fixture, public=True))

    def test_public_candidate(self):
        self.assertEqual(validate(self.candidate(), public=True), [])

    def test_invalid_inputs(self):
        edits = [
            lambda n: n["sources"].append(copy.deepcopy(n["sources"][0])),
            lambda n: n["sections"][0]["blocks"][0].update(source_ids=["missing"]),
            lambda n: n["sources"][0].update(coverage="metadata_only"),
            lambda n: n["sections"][1]["blocks"][0]["rows"].append(["short"]),
            lambda n: n.update(updated_at="2026-12-16T00:00:00+08:00"),
            lambda n: n.update(created_at="not-a-date"),
            lambda n: n["sources"][0].update(url="javascript:alert(1)"),
            lambda n: n["sections"][0].update(id="wrong"),
            lambda n: n["distribution"].update(public_web="blocked"),
        ]
        for edit in edits:
            with self.subTest(edit=edit):
                n = self.candidate()
                edit(n)
                self.assertTrue(validate(n, public=True))

    def test_escaping_and_table(self):
        n = self.candidate()
        n["sections"][0]["blocks"][0]["text"] = "<script>alert(1)</script>"
        html = render_note(n)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("<table>", html)
        self.assertIn('href="#source-s1"', html)

    def test_archive_isolation_and_revision(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            n = self.candidate()
            folder = root / n["note_id"]
            folder.mkdir()
            (folder / "v1.json").write_text(json.dumps(n), encoding="utf-8")
            second = copy.deepcopy(n)
            second["revision"] = 2
            second["title"] = "Second"
            (folder / "v2.json").write_text(json.dumps(second), encoding="utf-8")
            bad = root / "invalid"
            bad.mkdir()
            (bad / "v1.json").write_text("{}", encoding="utf-8")
            notes, errors = load_notes(root)
            self.assertEqual([x["revision"] for x in notes], [2])
            self.assertEqual(len(errors), 1)
            with self.assertRaises(ValueError):
                load_notes(root, strict=True)
            (folder / "v2.json").write_text("{}", encoding="utf-8")
            self.assertEqual(load_notes(root)[0], [])

    def test_duplicate_json_keys(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "duplicate.json"
            p.write_text('{"x":1,"x":2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                read_json(p)


if __name__ == "__main__":
    unittest.main()
