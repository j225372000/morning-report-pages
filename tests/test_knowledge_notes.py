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


    def test_archive_search_markup(self):
        from scripts.knowledge_notes import render_archive
        from html.parser import HTMLParser
        n = self.candidate()
        n["tags"] = ["AOCI", "<tag>"]
        n["sections"][0]["blocks"][0]["text"] = '內文獨有字詞 " <script>'
        class Parser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.cards = []
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if "data-note-id" in attrs:
                    self.cards.append(attrs)
        html = render_archive([n])
        p = Parser()
        p.feed(html)
        self.assertEqual(len(p.cards), 1)
        self.assertIn('內文獨有字詞 " <script>', p.cards[0]["data-search"])
        self.assertNotIn("<script>", html)
        self.assertEqual(json.loads(p.cards[0]["data-tags"]), n["tags"])
        self.assertIn("?tag=%3Ctag%3E", html)
        self.assertIn('id="notes-empty" hidden', html)
        self.assertNotIn('id="notes-empty" hidden', render_archive([]))

    def test_duplicate_json_keys(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "duplicate.json"
            p.write_text('{"x":1,"x":2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                read_json(p)



class NotionAdapterTests(unittest.TestCase):
    def test_payload_and_guard(self):
        from scripts.knowledge_notes_notion import prepare
        n = read_json(ROOT / "skills/knowledge-notes/fixtures/general.example.json")
        with self.assertRaises(ValueError):
            prepare(n)
        n["note_id"] = "synthetic-adapter-in-memory"
        n["distribution"] = {"public_web": "blocked", "notion": "eligible", "reason": "Private test only"}
        b = n["sections"][0]["blocks"]
        b[0]["text"] = "Literal <script> & **text**"
        common = {"origin":"editorial","source_ids":[]}
        b.extend([
            {**common,"type":"heading","level":1,"text":"Heading"},
            {**common,"type":"list","ordered":False,"items":["A","B"]},
            {**common,"type":"sequence","steps":["first","second"]},
            {**common,"type":"quote","source_ids":["s1"],"text":"original","translation":"譯文","attribution":"author","locator":"page 1"},
            {**common,"type":"link","label":"source","url":"https://example.org"}
        ])
        result = prepare(n)
        self.assertEqual(result["properties"]["筆記識別碼"], n["note_id"])
        self.assertEqual(result["properties"]["版本"], 1)
        self.assertEqual(result["properties"]["分析模式"], "一般知識")
        self.assertNotIn("網站網址", result["properties"])
        for expected in ["<table header-row=", "Heading", "first", "second", "original", "譯文", "page 1", "https://example.org", r"\<script\>"]:
            self.assertIn(expected, result["content"])
        with self.assertRaises(ValueError):
            prepare(n, "https://example.org")


class VisualNotesTests(unittest.TestCase):
    def candidate(self):
        n = read_json(ROOT / "skills/knowledge-notes/fixtures/general.example.json")
        n["note_id"] = "synthetic-visual-in-memory"
        n["schema_version"] = "1.1.0"
        n["distribution"] = {"public_web": "eligible", "notion": "eligible", "reason": None}
        common = {"origin": "ai_analysis", "source_ids": []}
        for layout, length in (("flow", 2), ("timeline", 3), ("rings", 3), ("hub", 5)):
            n["sections"][1]["blocks"].append({**common, "type":"diagram", "title":"關聯測試 " + layout,
                "description":"條件說明", "layout":layout, "nodes":[{"label":"節點 " + str(i),"detail":"可搜尋文字 <script>"} for i in range(length)]})
        n["sections"][2]["blocks"].append({**common,"type":"reflection_prompts","title":"思考問題","prompts":["如何檢核？", "還有哪些可能性？"]})
        return n

    def test_visual_compatibility_and_escaping(self):
        from scripts.knowledge_notes import render_archive
        from scripts.knowledge_notes_notion import prepare
        n = self.candidate()
        self.assertEqual(validate(n, public=True), [])
        html = render_note(n)
        for cls in ("nv-flow", "nv-timeline", "nv-rings", "nv-hub", "nv-reflection"):
            self.assertIn(cls, html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("可搜尋文字", render_archive([n]))
        self.assertIn("如何檢核", render_archive([n]))
        self.assertIn('href="_visual-preview/"', render_archive([n], preview_available=True))
        self.assertNotIn('href="_visual-preview/"', render_archive([n]))
        notion = prepare(n)["content"]
        for value in ("關聯測試 flow", "時間軸", "由內至外", "核心概念及關聯", "如何檢核？", "回答不儲存或同步"):
            self.assertIn(value, notion)
        n["schema_version"] = "1.0.0"
        self.assertTrue(validate(n, public=True))

    def test_invalid_visual_data(self):
        edits = [
            lambda n: n["sections"][1]["blocks"][-1].update(layout="script"),
            lambda n: n["sections"][1]["blocks"][-2]["nodes"].pop(),
            lambda n: n["sections"][1]["blocks"][-1]["nodes"][0].update(html="<script>"),
            lambda n: n["sections"][1]["blocks"][-1].update(source_ids=["missing"]),
            lambda n: n["sections"][2]["blocks"][-1].update(prompts=["same","same"]),
            lambda n: n["sections"][2]["blocks"][-1].update(answer="private"),
            lambda n: n["sections"][1]["blocks"][-1]["nodes"][0].update(label="x"*41),
        ]
        for edit in edits:
            with self.subTest(edit=edit):
                n=self.candidate()
                edit(n)
                self.assertTrue(validate(n, public=True))

    def test_formal_visual_revision_is_the_archive_destination(self):
        from scripts.knowledge_notes import load_notes, render_archive
        config=read_json(ROOT / "site/notes-visual-demo.json")
        notes, errors=load_notes(ROOT / "knowledge-notes")
        self.assertEqual(errors, [])
        n=next(n for n in notes if n["note_id"]==config["source_note_id"])
        self.assertGreater(n["revision"], config["source_revision"])
        self.assertEqual(validate(n, public=True), [])
        html=render_note(n)
        for cls in ("nv-flow", "nv-rings", "nv-hub", "nv-reflection"):
            self.assertIn(cls, html)
        self.assertNotIn("原筆記未更動", html)
        archive=render_archive(notes)
        self.assertIn('href="'+n["note_id"]+'/"', archive)
        self.assertIn("圖形化閱讀", archive)
        self.assertNotIn('href="_visual-preview/"', archive)

    def test_demo_is_a_visualization_of_public_source_only(self):
        from scripts.knowledge_notes import make_visual_preview
        config=read_json(ROOT / "site/notes-visual-demo.json")
        original=read_json(ROOT / "knowledge-notes" / config["source_note_id"] / "v1.json")
        snapshot=copy.deepcopy(original)
        n=make_visual_preview([original],config)
        self.assertIsNotNone(n)
        self.assertEqual(original,snapshot)
        self.assertEqual(n["sources"],original["sources"])
        self.assertEqual(n["note_id"],original["note_id"])
        self.assertIn("原筆記未更動", render_note(n,preview=True))
        self.assertIsNone(make_visual_preview([],config))
        newer=copy.deepcopy(original); newer["revision"]=2
        self.assertIsNone(make_visual_preview([newer],config))


class DomainNotesTests(unittest.TestCase):
    def candidate(self):
        n=read_json(ROOT / "knowledge-notes/2026-12-20-nonattachment-emotional-agency/v2.json")
        n["note_id"]="synthetic-domain-in-memory"
        n.update(schema_version="1.2.0",general_domain="philosophy",related_domains=["psychology-behavior"])
        return n

    def test_v12_new_note_domain_and_heading_contract(self):
        from scripts.knowledge_notes import GENERAL_DOMAINS, domain_info, render_archive
        from scripts.knowledge_notes_notion import prepare
        n=self.candidate()
        self.assertEqual(validate(n, public=True), [])
        self.assertEqual(domain_info(n, {"synthetic-domain-in-memory":{"general_domain":"other","related_domains":[]}}), ("philosophy",["psychology-behavior"]))
        schema=read_json(ROOT / "skills/knowledge-notes/output-schema.json")
        self.assertEqual(list(GENERAL_DOMAINS),schema["properties"]["general_domain"]["enum"])
        self.assertEqual(list(GENERAL_DOMAINS),schema["properties"]["related_domains"]["items"]["enum"])
        html=render_note(n)
        self.assertIn("哲學與思想",html)
        self.assertIn("相關領域：心理與行為",html)
        self.assertIn('data-domain="philosophy"',render_archive([n]))
        self.assertIn("主要領域：哲學與思想",prepare(n)["content"])
        self.assertIn("相關領域：心理與行為",prepare(n)["content"])

    def test_invalid_domains_and_structure_rejected(self):
        edits=[
            lambda n: n.pop("general_domain"),
            lambda n: n.pop("related_domains"),
            lambda n: n.update(general_domain="invented"),
            lambda n: n.update(related_domains=["philosophy"]),
            lambda n: n.update(related_domains=["other","other"]),
            lambda n: n.update(related_domains=["other","history-society","culture-arts","health-sports"]),
            lambda n: n.update(schema_version="1.1.0"),
            lambda n: n["sections"][0].update(title="舊標題"),
            lambda n: n["sections"][0]["blocks"][0].update(text="錯誤標題"),
            lambda n: n.update(mode="finance"),
        ]
        for edit in edits:
            n=self.candidate()
            edit(n)
            with self.subTest(edit=edit):
                self.assertTrue(validate(n,public=True))

    def test_legacy_notes_keep_revisions_and_group_once(self):
        from scripts.knowledge_notes import domain_info, render_archive
        from collections import Counter
        legacy=read_json(ROOT / "site/notes-domain-legacy.json")
        notes, errors=load_notes(ROOT / "knowledge-notes")
        self.assertEqual(errors,[])
        general=[n for n in notes if n["mode"]=="general"]
        self.assertEqual(set(legacy),{n["note_id"] for n in general if n["note_id"] in legacy})
        indexed=[n for n in general if n["note_id"] in legacy]
        self.assertEqual(len(indexed),7)
        counts=Counter(domain_info(n,legacy)[0] for n in indexed)
        self.assertEqual(counts, {"psychology-behavior":5,"philosophy":1,"management-work":1})
        self.assertTrue(all(domain_info(n,legacy)==("",[]) for n in notes if n["mode"]!="general"))
        original=copy.deepcopy(indexed[0])
        html=render_archive(notes, legacy_domains=legacy)
        self.assertEqual(indexed[0],original)
        self.assertEqual(html.count('data-note-id='),len(notes))
        self.assertIn('data-domain-choice="philosophy"',html)
        self.assertIn('data-mode-choice="general"',html)
        self.assertIn('data-domain="philosophy"',html)
        self.assertIn('data-domain-choice="natural-sciences"',html)
        self.assertEqual(domain_info(indexed[0],{}),("unclassified",[]))


if __name__ == "__main__":
    unittest.main()
