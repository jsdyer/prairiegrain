"""Prepare the Grain Commission's grain-deliveries CSV for offline exploration."""
import argparse
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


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
    parser.add_argument("--csv", type=Path, help="Use a downloaded copy of the configured source file")
    parser.add_argument("--retrieved", type=date.fromisoformat, default=date.today(),
                        help="Date this source file was actually retrieved")
    args = parser.parse_args()
    config = json.loads((ROOT / "sources.json").read_text())
    if args.csv:
        raw = args.csv.read_bytes()
    else:
        request = Request(config["csv"], headers={"User-Agent": "CoolCode Prairie Grain data importer"})
        with urlopen(request, timeout=60) as response:
            raw = response.read()
    data, status = prepare(raw, config)
    status["retrieved_at"] = args.retrieved.isoformat()
    target = ROOT / "web/data"
    target.mkdir(parents=True, exist_ok=True)
    # All source/schema checks have passed before either file is written.
    (target / "grain.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    (target / "status.json").write_text(json.dumps(status, indent=2) + "\n")
    print(f'{status["records"]:,} source rows, {status["stations"]} shipping points, {status["years"]} crop years')


if __name__ == "__main__":
    main()
