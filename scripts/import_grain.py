"""Prepare the Grain Commission's grain-deliveries CSV for offline exploration."""
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPException
from io import StringIO
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = "/content/dam/cgc-ccg/documents/statistiques-statistics/grain-deliveries-prairie-points/"
COMMISSION_PATH = "/en/grain-research/statistics/grain-deliveries/"
COMMISSION_PUBLICATION = "https://grainscanada.gc.ca" + COMMISSION_PATH


class EditionTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.cells = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.cells = []
            self.links = []
            self.cell = None
        elif self.cells is not None and tag == "td":
            self.cell = []
        elif self.cells is not None and tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)

    def handle_data(self, data):
        if self.cells is not None and self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.cells is not None and tag == "td" and self.cell is not None:
            self.cells.append("".join(self.cell).strip())
            self.cell = None
        elif self.cells is not None and tag == "tr":
            if self.cells and re.fullmatch(r"\d{4}[-–]\d{4}", self.cells[0]):
                self.rows.append((self.cells[0].replace("–", "-"), self.links))
            self.cells = None


def latest_edition(raw, landing):
    html = raw.decode("utf-8-sig")
    if landing == COMMISSION_PUBLICATION:
        editions = re.findall(r"<li>\s*(\d{4})\s+to\s+(\d{4})\s*<ul\b[^>]*>(.*?)</ul>", html, re.S)
        rows = [(start + "-" + end, re.findall(r'<a\s+href="([^"]+)"', links))
                for start, end, links in editions]
        host, downloads = "grainscanada.gc.ca", COMMISSION_PATH
    else:
        table = EditionTable()
        table.feed(html)
        rows = table.rows
        host, downloads = "www.canada.ca", DOWNLOADS
    if not rows:
        raise ValueError("No crop-year rows found in the Grain Commission publication")
    edition = max(year for year, _ in rows)
    links = [urljoin(landing, href) for year, row in rows if year == edition for href in row]
    csvs = [url for url in links if urlsplit(url).path.casefold().endswith(".csv")]
    if len(csvs) != 1:
        raise ValueError(f"Expected one CSV for the newest crop year, {edition}")
    parts = urlsplit(csvs[0])
    if (parts.scheme != "https" or parts.netloc != host or parts.query or parts.fragment
            or not parts.path.startswith(downloads)):
        raise ValueError("Unexpected Canadian Grain Commission download location")
    return edition, csvs[0]


def download(url, timeout=60):
    request = Request(url, headers={"User-Agent": "CoolCode Prairie Grain data importer"})
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def retrieve_latest(config):
    minimum_edition = config["edition"]
    for landing in (config["landing"], COMMISSION_PUBLICATION):
        try:
            edition, url = latest_edition(download(landing, timeout=25), landing)
            if edition < minimum_edition:
                raise ValueError(f"The publication at {landing} is older than expected ({minimum_edition})")
            minimum_edition = edition
            return edition, url, download(url), landing
        except (OSError, HTTPException) as error:
            if landing == COMMISSION_PUBLICATION:
                raise
            print(f"Canada.ca download unavailable ({type(error).__name__}). Trying the Commission's publication.")


def prepare(raw, config):
    source = csv.DictReader(StringIO(raw.decode("utf-8-sig")))
    expected = {"crop_year", "grain", "Province", "Station", "deliveries_kT"}
    if set(source.fieldnames or []) != expected:
        raise ValueError("The CSV column names have changed")
    stations, crops, years = set(), set(), set()
    observations = {}
    for row in source:
        province = row["Province"].strip()
        station = row["Station"].strip().upper().title()
        crop = row["grain"].strip()
        year = row["crop_year"].strip()
        if not re.fullmatch(r"\d{4}-\d{4}", year) or int(year[5:]) != int(year[:4]) + 1:
            raise ValueError(f"Invalid crop year {year}")
        kg = Decimal(row["deliveries_kT"]) * 1_000_000
        if not station or not province or not crop or not kg.is_finite() or kg < 0 or kg != int(kg):
            raise ValueError(f"Invalid delivery row {row}")
        key = (province, station, year, crop)
        if key in observations:
            raise ValueError(f"Duplicate station/year/crop row {key}")
        observations[key] = int(kg)
        years.add(year)
        stations.add((province, station))
        crops.add(crop)
    if not years or max(years) != config["edition"]:
        raise ValueError("Latest crop year differs from the selected edition")
    provinces = sorted({p for p, _ in stations})
    stations, crops, years = sorted(stations), sorted(crops), sorted(years)
    crop_ids = {crop: i for i, crop in enumerate(crops)}
    year_ids = {year: i for i, year in enumerate(years)}
    station_ids = {station: i for i, station in enumerate(stations)}
    groups = defaultdict(list)
    for (province, station, year, crop), kg in sorted(observations.items()):
        groups[(station_ids[province, station], year_ids[year])].extend([crop_ids[crop], kg])
    series = [{"province": p, "name": name,
               "years": [groups.get((i, j)) for j in range(len(years))]}
              for i, (p, name) in enumerate(stations)]
    data = {"years": years, "crops": crops, "stations": series}
    status = {"edition": config["edition"], "first_year": years[0], "last_year": years[-1],
              "provinces": provinces, "stations": len(stations), "crops": len(crops),
              "years": len(years), "records": len(observations), "sha256": sha256(raw).hexdigest(),
              "source": config["csv"], "publisher": config["publisher"], "landing": config["landing"]}
    return data, status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--csv", type=Path, help="Use a downloaded copy of the configured source file")
    selection.add_argument("--latest", action="store_true", help="Check the publication index and import its newest CSV")
    parser.add_argument("--retrieved", type=date.fromisoformat, default=date.today(),
                        help="Date this source file was actually retrieved")
    args = parser.parse_args()
    config_path = ROOT / "sources.json"
    config = json.loads(config_path.read_text())
    saved_source = (config["edition"], config["csv"])
    target = ROOT / "web/data"
    status_path = target / "status.json"
    previous = json.loads(status_path.read_text()) if status_path.exists() else {}
    if args.latest:
        edition, csv_url, raw, check_source = retrieve_latest(config)
        config.update(edition=edition, csv=csv_url)
    else:
        raw = args.csv.read_bytes() if args.csv else download(config["csv"])
    data, status = prepare(raw, config)
    status["retrieved_at"] = args.retrieved.isoformat()
    if args.latest:
        prior_years = json.loads((target / "grain.json").read_text())["years"] if previous else []
        if set(prior_years).difference(data["years"]):
            raise ValueError("The newest edition omits historical coverage. The saved series was kept")
        status["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        status["check_source"] = check_source
        if status["sha256"] == previous.get("sha256"):
            status["retrieved_at"] = previous["retrieved_at"]
            status["source"] = previous["source"]
            config["csv"] = saved_source[1]
    elif previous.get("checked_at"):
        status["checked_at"] = previous["checked_at"]
        if previous.get("check_source"):
            status["check_source"] = previous["check_source"]
    target.mkdir(parents=True, exist_ok=True)
    # All source/schema checks have passed before either file is written.
    (target / "grain.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    status_path.write_text(json.dumps(status, indent=2) + "\n")
    if args.latest and (config["edition"], config["csv"]) != saved_source:
        config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n")
    print(f'{status["records"]:,} source rows, {status["stations"]} shipping points, {status["years"]} crop years')


if __name__ == "__main__":
    main()
