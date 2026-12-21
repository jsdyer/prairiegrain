from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree.ElementTree import parse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata
from comparisons import facts
from import_grain import COMMISSION_PUBLICATION, DOWNLOADS, latest_edition, prepare, retrieve_latest


class GrainTests(unittest.TestCase):
    def test_latest_official_csv_follows_the_greatest_listed_crop_year(self):
        landing = "https://www.canada.ca/grain.html"
        old, new = DOWNLOADS + "old.csv", DOWNLOADS + "new.csv"
        table = (f'<tr><td>2024-2025</td><td><a href="{old}">CSV</a></td></tr>'
                 f'<tr><td>2025-2026</td><td><a href="{new}">CSV</a></td></tr>')
        self.assertEqual(latest_edition(table.encode(), landing), ("2025-2026", "https://www.canada.ca" + new))
        with self.assertRaisesRegex(ValueError, "Expected one CSV"):
            latest_edition(table.replace(new, new.replace(".csv", ".xlsx")).encode(), landing)
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            latest_edition(table.replace(new, "https://wrong.example" + new).encode(), landing)

    def test_official_fallback_keeps_the_newest_known_edition(self):
        landing = "https://www.canada.ca/grain.html"
        link = "2024-25/gdpp-2024-25-en.csv"
        mirror = f'<li>2024 to 2025<ul><li><a href="{link}">CSV</a></li></ul></li>'.encode()
        config = {"landing": landing, "edition": "2024-2025"}
        with patch("import_grain.download", side_effect=[TimeoutError(), mirror, b"csv"]):
            self.assertEqual(retrieve_latest(config),
                             ("2024-2025", COMMISSION_PUBLICATION + link, b"csv", COMMISSION_PUBLICATION))
        primary = f'<tr><td>2025-2026</td><td><a href="{DOWNLOADS}new.csv">CSV</a></td></tr>'.encode()
        with patch("import_grain.download", side_effect=[primary, TimeoutError(), mirror]):
            with self.assertRaisesRegex(ValueError, "older than expected"):
                retrieve_latest(config)

    def test_import_quantity_normalization_and_extra_station(self):
        raw = b"crop_year,grain,Province,Station,deliveries_kT\n2023-2024,Oat,Alberta,Huxley,0.000001\n2024-2025,Wheat,Alberta,HUXLEY,120\n2024-2025,Peas,Alberta,ADDITIONAL,0\n"
        data, status = prepare(raw, {"edition":"2024-2025","csv":"file","publisher":"CGC","landing":"url"})
        self.assertEqual(status["stations"],2)
        self.assertEqual(status["sha256"],sha256(raw).hexdigest())
        self.assertEqual(data["stations"][1]["years"][0][-1],1)
        self.assertIsNone(data["stations"][0]["years"][0])
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            prepare(raw + b"2024-2025,Wheat,Alberta,Huxley,120\n",{"edition":"2024-2025"})

    def test_snapshot_reconciles_and_well_known_row(self):
        source, data, config = facts(ROOT)
        self.assertEqual(sum(len(row) // 2 for s in data["stations"] for row in s["years"] if row),source["records"])
        self.assertEqual(source["edition"],data["years"][-1])
        station = next(s for s in data["stations"] if s["name"] == "Acheson" and s["province"]=="Alberta")
        source_row = station["years"][data["years"].index("2006-2007")]
        wheat_kg = dict(zip(source_row[::2],source_row[1::2]))[data["crops"].index("Wheat")]
        self.assertGreater(wheat_kg, 0)
        if source["sha256"] == "2d9cd0a8afbb2ee78bd7876b667ed50208b6d6d745110100a90e04ffc796d78c":
            self.assertEqual(wheat_kg, 128682767)

    def test_canonical_comparison_pages_and_sitemap(self):
        build()
        root = ROOT / "dist"
        links = [l.text for l in parse(root / "sitemap.xml").getroot().findall("./{*}url/{*}loc")]
        self.assertEqual(len(links), 2 + sum(len(facts(ROOT)[2][group]) for group in ("comparisons", "histories")))
        for link in links:
            page = (root / link.removeprefix("https://coolcode.ca/prairiegrain/") / "index.html").read_text()
            self.assertIn('rel="canonical" href="' + link + '"',page)
            self.assertIn("Canadian Grain Commission",page)
            self.assertNotIn("{{",page)
        _, data, _ = facts(ROOT)
        stations = {s["name"]: s["years"] for s in data["stations"] if s["province"] == "Saskatchewan"}
        rows = next(row_a for row_a, row_b in reversed(list(zip(stations["Saskatoon"], stations["Moose Jaw"])))
                    if row_a and row_b)
        self.assertIn(f'{sum(rows[1::2]) / 1000:,.0f} tonnes',
                      (root / "results/saskatoon-and-moose-jaw/index.html").read_text())
