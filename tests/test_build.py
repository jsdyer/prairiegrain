from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from xml.etree.ElementTree import parse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata
from comparisons import facts
from import_grain import prepare


class GrainTests(unittest.TestCase):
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
        self.assertEqual(dict(zip(source_row[::2],source_row[1::2]))[data["crops"].index("Wheat")],128682767)

    def test_canonical_comparison_pages_and_sitemap(self):
        build()
        root = ROOT / "dist"
        links = [l.text for l in parse(root / "sitemap.xml").getroot().findall("./{*}url/{*}loc")]
        self.assertEqual(len(links), 2 + len(facts(ROOT)[2]["comparisons"]))
        for link in links:
            page = (root / link.removeprefix("https://coolcode.ca/prairiegrain/") / "index.html").read_text()
            self.assertIn('rel="canonical" href="' + link + '"',page)
            self.assertIn("Canadian Grain Commission",page)
            self.assertNotIn("{{",page)
        self.assertIn("1,264,151 tonnes",(root / "results/saskatoon-and-moose-jaw/index.html").read_text())
