from copy import deepcopy
from html import unescape
import json
from pathlib import Path
import re
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build
from comparisons import facts
from stations import Season, history, profile


class StationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.data, cls.config = facts(ROOT)
        cls.points = {(p["province"], p["name"]): p for p in cls.data["stations"]}
        build()

    def test_routing_and_underlying_records(self):
        output = ROOT / "dist"
        directory = (output / "results/index.html").read_text()
        main = (output / "index.html").read_text()
        for story in self.config["histories"]:
            with self.subTest(story=story):
                slug = story["slug"]
                self.assertIn(f'./{slug}/', directory)
                self.assertIn(f'./results/{slug}/', main)
                page = (output / "results" / slug / "index.html").read_text()
                self.assertEqual(page.count("<h1>"), 1)
                self.assertEqual(page.count("/assets/tool-metrics.js"), 1)
                self.assertIn('rel="icon"', page)
                graph = json.loads(re.search('ld\\+json">(.*?)</script>', page)[1])["@graph"]
                self.assertEqual(graph[1]["distribution"]["contentUrl"], self.source["source"])
                self.assertIn(f'/{slug}/', graph[0]["url"])
                timeline = page.split('class="series-table"')[1].split('</table>')[0]
                point = self.points[story["province"], story["station"]]
                entries = re.findall(r'<tr><th scope="row"><a href="([^"]+)".*?</th><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td>', timeline)
                self.assertEqual(len(entries), len(self.data["years"]))
                for year, raw, (link, share, leader, tonnes) in zip(self.data["years"], point["years"], reversed(entries), strict=True):
                    row = {self.data["crops"][i]: kg for i, kg in zip(raw[::2], raw[1::2])}
                    self.assertEqual(tonnes, f"{sum(row.values()) / 1000:,.1f}")
                    self.assertEqual(leader, max(row, key=row.get))
                    self.assertEqual(parse_qs(urlsplit(unescape(link)).query), {
                        "a": [story["province"] + "/" + story["station"]],
                        "b": [story["province"] + "/" + story["peer"]],
                        "year": [year], "crop": [story["crop"]], "mode": ["share"]})
                    if story["crop"] not in row:
                        self.assertEqual(share, "No row")
                    else:
                        frac = row[story["crop"]] / sum(row.values())
                        self.assertTrue(share.startswith("&lt;0.1%" if 0 < frac < .001 else f"{frac:.1%}"))

    def test_first_edition_has_distinct_answer_to_each_question(self):
        if self.source["sha256"] != "2d9cd0a8afbb2ee78bd7876b667ed50208b6d6d745110100a90e04ffc796d78c":
            self.skipTest("Historical examples apply to the launch edition")
        for slug, facts_to_check in {
                "dawson-creek-bc": ["2018–19 with 62,914.8 tonnes", "2019–20 with 21.3%"],
                "lethbridge-ab": ["In 2016–17, the order reversed", "Amber Durum reached 38.9%"],
                "regina-east-sk": ["2010–11 (50.2%)", "2024–25 (50.7%)"],
                "winnipeg-mb": ["128,029.8 tonnes in 2015–16", "in 2021–22", "from 2007–08"]
        }.items():
            text = re.sub("<[^>]+>", "", (ROOT / "dist/results" / slug / "index.html").read_text())
            for fact in facts_to_check:
                self.assertIn(fact, text)

    def test_incomplete_ambiguous_and_unreported_records(self):
        spec = self.config["histories"][0]
        pt = deepcopy(self.points[spec["province"], spec["station"]])
        for raw in [None, [0, 50, 1, 70, 2, 70], [0, 1, 2, 10, 2, 20], [0, 1, 1, 100]]:
            pt["years"][0] = raw
            with self.assertRaises(ValueError):
                history(self.data, pt)
        r = Season("2014-2015", {"Wheat": 0, "Flaxseed": 1, "Oat": 9000})
        self.assertEqual(r.percent("Wheat"), "0.0%")
        self.assertEqual(r.percent("Peas"), "No row")
        self.assertEqual(r.percent("Flaxseed"), "&lt;0.1%")

    def test_new_station_can_use_existing_series(self):
        extra = dict(slug="fort-st-john-bc", province="British Columbia", station="Fort St John",
                     peer="Dawson Creek", crop="Peas", question="volume")
        title, _, body = profile(extra, self.data, self.points, self.source, self.config)
        self.assertIn("Fort St John", title)
        self.assertIn("British+Columbia%2FFort+St+John", body)
        with self.assertRaisesRegex(ValueError, "Invalid station"):
            profile(dict(extra, slug="../outside"), self.data, self.points, self.source, self.config)
