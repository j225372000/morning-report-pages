import copy
import unittest

from markdown_it import MarkdownIt
from scripts.dual_version import polished_news_v2


class DualVersionTests(unittest.TestCase):
    def setUp(self):
        self.md = MarkdownIt("commonmark", {"html": False, "breaks": True})
        self.news = ("## 國際重大新聞\n\n### N01｜查核標題\n\n"
                     "政策利率為2.00%，前值1.75%。\n\n"
                     "景氣仍面臨壓力，詳見[內文連結](https://example.com/example)。\n\n"
                     "來源：[原始新聞](https://example.com/news)\n\n"
                     "### N02｜待補\n\n待補：尚未完成。\n\n"
                     "## 其他章節\n\n其他內容。\n")
        self.payload = {"schema_version": 2, "articles": {"N01": {
            "checked_title": "N01｜查核標題",
            "checked_body": ("政策利率為2.00%，前值1.75%。\n\n"
                             "景氣仍面臨壓力，詳見[內文連結](https://example.com/example)。"),
            "title": "政策利率上調",
            "body": ("政策利率由1.75%調整至2.00%。\n\n"
                     "惟景氣壓力仍在，詳見[內文連結](https://example.com/example)。")
        }}}

    def render(self, payload=None, news=None):
        return polished_news_v2(news or self.news, payload or self.payload, self.md)

    def test_full_article_preserves_checked_and_sources(self):
        html = self.render()
        self.assertIn("<h3>N01｜政策利率上調</h3>", html)
        self.assertIn("N01｜查核標題", html)
        self.assertIn("政策利率由1.75%調整至2.00%", html)
        self.assertIn("政策利率為2.00%，前值1.75%", html)
        self.assertEqual(html.count("https://example.com/news"), 1)
        self.assertIn("N02｜待補", html)
        self.assertIn("其他內容。", html)

    def test_stale_source_fails(self):
        self.assertEqual(self.render(news=self.news.replace("1.75%", "1.50%")), "")

    def test_identical_or_punctuation_only_fails(self):
        self.payload["articles"]["N01"]["body"] = self.payload["articles"]["N01"]["checked_body"].replace("，", "、")
        self.assertEqual(self.render(), "")

    def test_number_and_link_checks(self):
        for before, after in (("2.00%", "2.50%"), ("https://example.com/example", "https://example.com/other")):
            payload = copy.deepcopy(self.payload)
            payload["articles"]["N01"]["body"] = payload["articles"]["N01"]["body"].replace(before, after)
            self.assertEqual(self.render(payload=payload), "")

    def test_wrong_title_or_extra_article_fails(self):
        payload = copy.deepcopy(self.payload)
        payload["articles"]["N01"]["title"] = "政策利率升至3%"
        self.assertEqual(self.render(payload=payload), "")
        payload = copy.deepcopy(self.payload)
        payload["articles"]["N02"] = payload["articles"]["N01"]
        self.assertEqual(self.render(payload=payload), "")

    def test_missing_article_fails(self):
        news = self.news.replace("### N02｜待補\n\n待補：尚未完成。", "### N02｜第二則\n\n實質內容。")
        self.assertEqual(self.render(news=news), "")

    def test_only_paragraphs(self):
        self.payload["articles"]["N01"]["body"] = "- " + self.payload["articles"]["N01"]["body"]
        self.assertEqual(self.render(), "")


    def version3(self):
        payload = copy.deepcopy(self.payload)
        payload["schema_version"] = 3
        payload["articles"]["N01"]["omitted_numbers"] = []
        return payload

    def test_v3_all_numbers_retained(self):
        self.assertIn("潤飾版", self.render(self.version3()))

    def test_v3_explicit_optional_omission_keeps_full_checked(self):
        payload = self.version3()
        article = payload["articles"]["N01"]
        article["body"] = ("政策利率目前為2.00%。\\n\\n"
                           "惟景氣壓力仍在，詳見[內文連結](https://example.com/example)。")
        article["omitted_numbers"] = ["1.75"]
        html = self.render(payload)
        self.assertIn("政策利率目前為2.00%", html)
        self.assertIn("政策利率為2.00%，前值1.75%", html)
        self.assertIn("查核版", html)
        self.assertEqual(html.count("https://example.com/news"), 1)

    def test_v3_missing_omission_fails(self):
        payload = self.version3()
        payload["articles"]["N01"]["body"] = payload["articles"]["N01"]["body"].replace("由1.75%調整至", "維持")
        self.assertEqual(self.render(payload), "")

    def test_v3_cannot_invent_number_with_omission(self):
        payload = self.version3()
        article = payload["articles"]["N01"]
        article["body"] = article["body"].replace("1.75%", "1.50%")
        article["omitted_numbers"] = ["1.75"]
        self.assertEqual(self.render(payload), "")

    def test_v3_duplicate_omission_or_numeric_type_fails(self):
        for omissions in (["1.75", "1.75"], [1.75], ["1.75%"], ["bogus"], "1.75"):
            payload = self.version3()
            article = payload["articles"]["N01"]
            article["body"] = article["body"].replace("由1.75%調整至", "維持")
            article["omitted_numbers"] = omissions
            self.assertEqual(self.render(payload), "")

    def test_v3_link_and_identical_rejections_remain(self):
        payload = self.version3()
        article = payload["articles"]["N01"]
        article["body"] = article["body"].replace("https://example.com/example", "https://example.com/other")
        self.assertEqual(self.render(payload), "")
        payload = self.version3()
        payload["articles"]["N01"]["body"] = payload["articles"]["N01"]["checked_body"]
        self.assertEqual(self.render(payload), "")

    def test_v3_unknown_version_or_missing_field_fails(self):
        payload = self.version3()
        del payload["articles"]["N01"]["omitted_numbers"]
        self.assertEqual(self.render(payload), "")
        payload = self.version3()
        payload["schema_version"] = 4
        self.assertEqual(self.render(payload), "")

    def test_v2_still_rejects_numeric_omission(self):
        payload = copy.deepcopy(self.payload)
        payload["articles"]["N01"]["body"] = payload["articles"]["N01"]["body"].replace("由1.75%調整至", "維持")
        self.assertEqual(self.render(payload), "")


if __name__ == "__main__":
    unittest.main()
