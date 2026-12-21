"""Station histories and links into the matching Prairie Grain comparisons."""
from dataclasses import dataclass
from html import escape
from math import ceil
import re
from urllib.parse import urlencode


def year_label(year):
    return year[:4] + "–" + year[-2:]


def tonnes(kg):
    if kg is None:
        return "No row"
    return "&lt;0.1" if 0 < kg < 100 else f"{kg / 1000:,.1f}"


@dataclass(frozen=True)
class Season:
    year: str
    amounts: dict

    @property
    def label(self):
        return year_label(self.year)

    @property
    def total(self):
        return sum(self.amounts.values())

    @property
    def leader(self):
        return max(self.amounts, key=self.amounts.get)

    def share(self, crop):
        return 100 * self.amounts[crop] / self.total

    def percent(self, crop):
        if crop not in self.amounts:
            return "No row"
        share = self.share(crop)
        return "&lt;0.1%" if 0 < share < 0.1 else f"{share:.1f}%"


def history(data, point):
    seasons = []
    for year, values in zip(data["years"], point["years"], strict=True):
        if not values or len(values) % 2:
            raise ValueError(f"Missing or incomplete delivery records at {point['name']} in {year}")
        amounts = {data["crops"][i]: kg for i, kg in zip(values[::2], values[1::2])}
        if (len(amounts) != len(values) // 2 or any(v < 0 for v in amounts.values())
                or sum(v > 0 for v in amounts.values()) < 3
                or list(amounts.values()).count(max(amounts.values())) != 1):
            raise ValueError(f"Review the crop mix or joint leaders at {point['name']} in {year}")
        seasons.append(Season(year, amounts))
    if len(seasons) < 3 or any(a.year[5:] != b.year[:4] for a, b in zip(seasons, seasons[1:])):
        raise ValueError("Expected consecutive crop years")
    return seasons


def app_link(spec, row, crop="all", ledger=False):
    prefix = spec["province"] + "/"
    query = urlencode({"a": prefix + spec["station"], "b": prefix + spec["peer"],
                       "year": row.year, "crop": crop, "mode": "share" if crop != "all" else "tonnes"})
    return "../../?" + escape(query) + ("#province-ledger" if ledger else "")


def links(config, prefix, omit=None):
    return "".join(
        f'<li><a href="{prefix}{escape(s["slug"])}/" data-point="{escape(s["province"] + "/" + s["station"])}">'
        f'{escape(s["station"])}, {escape(s["province"])}</a></li>'
        for s in config["histories"] if s["slug"] != omit)


def analysis(spec, seasons):
    """Different questions use the same crop-year records, always before rounding."""
    crop = spec["crop"]
    first, last = seasons[0], seasons[-1]
    reported = [r for r in seasons if crop in r.amounts]
    if last not in reported or len(reported) < 3:
        raise ValueError(f"Check {crop} reporting at {spec['station']}")
    led = [r for r in seasons if r.leader == crop]
    biggest = max(reported, key=lambda r: r.amounts[crop])
    highest = max(reported, key=lambda r: r.share(crop))
    key = spec["question"]

    def mark(row):
        return f'<a href="{app_link(spec, row, crop)}">{row.label}</a>'

    focus = escape(crop)
    if key == "volume":
        if first not in reported:
            raise ValueError("Volume comparison needs a reported first year")
        return (f"Did {focus.lower()} gain in both volume and share?",
                f'In {mark(first)}, {tonnes(first.amounts[crop])} tonnes of {focus.lower()} made up '
                f'{first.percent(crop)} of all deliveries. In {mark(last)}, that figure was '
                f'{tonnes(last.amounts[crop])} tonnes, or {last.percent(crop)}. '
                f'All crops combined went from {tonnes(first.total)} to {tonnes(last.total)} tonnes.',
                f'The largest volume came in {mark(biggest)} with {tonnes(biggest.amounts[crop])} tonnes. '
                f'The largest share came in {mark(highest)} with {highest.percent(crop)} of that year’s total.')
    if key == "crossover":
        other = spec["against"]
        if any(other not in r.amounts or crop not in r.amounts for r in seasons):
            raise ValueError("Both crops need a row in every comparison year")
        above = [r for r in seasons if r.amounts[crop] > r.amounts[other]]
        if not above or above[0] == first:
            raise ValueError("Check the crossover comparison")
        earlier = seasons[seasons.index(above[0]) - 1]
        second = escape(other)
        return (f"When did {focus} first pass {second}?",
                f'In {mark(earlier)}, {focus} accounted for {earlier.percent(crop)} of deliveries '
                f'and {second} for {earlier.percent(other)}. In {mark(above[0])}, the order reversed. '
                f'{focus} reached {above[0].percent(crop)} and {second} stood at {above[0].percent(other)}.',
                f'{focus} finished ahead of {second} in {len(above)} of the {len(seasons)} years in this series. '
                f'It led all crops in {len(led)} of those years. The source lists these categories separately.')
    if key == "majority":
        majority = [r for r in reported if r.amounts[crop] * 2 > r.total]
        if not majority:
            raise ValueError("Check the majority comparison")
        dates = " and ".join(f'{mark(r)} ({r.percent(crop)})' for r in majority)
        smallest = min(reported, key=lambda r: r.share(crop))
        return (f"When did {focus.lower()} make up more than half?",
                f'{focus} passed 50% of the reported tonnage in {len(majority)} of {len(seasons)} crop years, '
                f'{dates}. A crop can lead without crossing that threshold.',
                f'The smallest reported share was {smallest.percent(crop)} '
                f'in {mark(smallest)}. '
                f'The largest was {highest.percent(crop)} in {mark(highest)}.')
    if key == "rank":
        if not led:
            raise ValueError("Check the leadership comparison")
        return (f"Did {focus.lower()} lead in their biggest year?",
                f'{focus} reached {tonnes(biggest.amounts[crop])} tonnes in {mark(biggest)}, '
                f'the most recorded here. That was {biggest.percent(crop)} of all deliveries. '
                f'{escape(biggest.leader)} led that year with {tonnes(biggest.amounts[biggest.leader])} tonnes.',
                f'{focus} first took the lead in this series in {mark(led[0])} '
                f'with {tonnes(led[0].amounts[crop])} tonnes and a {led[0].percent(crop)} share. '
                f'The first published row for {focus.lower()} here is from {mark(reported[0])}.')
    raise ValueError(f"Unknown station question {key}")


def share_chart(crop, seasons):
    peak = max(row.share(crop) for row in seasons if crop in row.amounts)
    top = max(10, 10 * ceil(peak / 10))
    bars = []
    missing = ""
    for row in seasons:
        if crop in row.amounts:
            height = row.share(crop) * 100 / top
            bars.append(f'<i style="height:{height:.4f}%"></i>')
        else:
            bars.append('<i class="blank"></i>')
            missing = '<small>Stripes mark a missing row.</small>'
    return (f'<a class="share-chart" href="#years"><b>Share from {escape(crop.lower())}</b>'
            f'<div aria-hidden="true"><span>{top}%</span><div class="tracks">{"".join(bars)}</div>'
            f'<span>0%</span><div class="range"><span>{seasons[0].label}</span><span>{seasons[-1].label}</span></div></div>'
            f'{missing}<span>See yearly figures ↓</span></a>')


def timeline(spec, seasons):
    crop = spec["crop"]
    rows = []
    for row in reversed(seasons):
        share = row.percent(crop)
        if crop in row.amounts:
            share += f'<span class="rail" aria-hidden="true"><i style="width:{row.share(crop):.4f}%"></i></span>'
        rows.append(
            f'<tr><th scope="row"><a href="{app_link(spec, row, crop)}">{row.label}</a></th>'
            f'<td>{share}</td><td>{escape(row.leader)}</td><td>{tonnes(row.total)}</td></tr>')
    return "".join(rows)


def crop_table(spec, first, last):
    rows = []
    for crop in sorted(first.amounts.keys() | last.amounts.keys(), key=lambda c: (-last.amounts.get(c, -1), c)):
        selected = last if crop in last.amounts else first
        rows.append(
            f'<tr><th scope="row"><a href="{app_link(spec, selected, crop, True)}">{escape(crop)}</a></th>'
            f'<td>{first.percent(crop)}</td><td>{last.percent(crop)}</td><td>{tonnes(last.amounts.get(crop))}</td></tr>')
    return "".join(rows)


def provincial_comparison(spec, data, last):
    crop, province = spec["crop"], spec["province"]
    index = data["crops"].index(crop)
    amounts = []
    for station in data["stations"]:
        raw = station["years"][-1]
        if station["province"] == province and raw and index in raw[::2]:
            amounts.append(dict(zip(raw[::2], raw[1::2]))[index])
    total = sum(amounts)
    if total <= 0:
        raise ValueError(f"Review the provincial total for {crop}")
    focus = escape(crop.lower())
    station = escape(spec["station"])
    return (
        f'<section class="district"><h2>Where does {station} fit in?</h2>'
        f'<p>In {last.label}, {len(amounts)} shipping points in {escape(province)} reported '
        f'{tonnes(total)} tonnes of {focus} in total. {station} received {tonnes(last.amounts[crop])} tonnes, '
        f'or <strong>{last.amounts[crop] / total:.2%}</strong> of that amount.</p>'
        f'<p>That comparison follows one crop across the province. At {station}, '
        f'{focus} made up {last.percent(crop)} of deliveries across all crops.</p>'
        f'<a href="{app_link(spec, last, crop, True)}">Check the provincial calculation →</a></section>')


def profile(spec, data, points, source, config):
    station, province, crop = spec["station"], spec["province"], spec["crop"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", spec["slug"]):
        raise ValueError("Invalid station path")
    peer = points.get((province, spec["peer"]))
    if peer is None or station == spec["peer"] or (province, station) not in points:
        raise ValueError(f"Review the station pair for {station}")
    seasons = history(data, points[province, station])
    first, last = seasons[0], seasons[-1]
    if last.year != source["last_year"] or first.year != source["first_year"]:
        raise ValueError("Station history disagrees with edition dates")
    if not peer["years"][-1] or crop not in [data["crops"][i] for i in peer["years"][-1][::2]]:
        raise ValueError(f"Missing comparison crop at {peer['name']}")
    question, answer, detail = analysis(spec, seasons)
    title = f'Grain deliveries at {station}, {province}'
    description = (f'In {last.label}, primary elevators at {station} received {last.total/1000:,.0f} tonnes. '
                   f'{last.leader} led with {last.share(last.leader):.1f}% of reported deliveries.')
    focus, name, other = map(escape, (crop, station, peer["name"]))
    body = f'''<nav class="jump" aria-label="Station sections">
<a href="#mix">Crop mix</a><a href="#years">All {len(seasons)} years</a><a href="#method">Sources</a></nav>
<section class="reading-card">
<div><h2>{question}</h2><p>{answer}</p><p>{detail}</p></div>
{share_chart(crop, seasons)}
<a class="pair" href="{app_link(spec, last, crop)}">Compare {focus.lower()} at {name} and {other} →</a>
</section>
<section id="mix"><h2>How the crop mix changed</h2>
<p>{escape(first.leader)} led in {first.label} with {first.percent(first.leader)} of the total. Each column uses that year’s reported tonnes at {name}. Choose a crop to see how this station fits into the provincial figures.</p>
<table><caption class="sr">Shares in the first and latest crop years and latest tonnage</caption>
<thead><tr><th scope="col">Crop</th><th scope="col">{first.label} share</th><th scope="col">{last.label} share</th><th scope="col">{last.label} tonnes</th></tr></thead>
<tbody>{crop_table(spec, first, last)}</tbody></table>
<p class="fine">“No row” means the source has no entry for that crop and year. Its link opens the other year. Very small reported shares may appear as &lt;0.1%.</p>
<a class="action" href="{app_link(spec, last)}">Explore all crops at {name} in {last.label} →</a></section>
{provincial_comparison(spec, data, last)}
<section id="years"><h2>{focus} through the years</h2>
<p>Bars show the share from {focus.lower()} each year on a 0–100% scale. The last column includes all crops. Choose any year to compare {name} and {other}.</p>
<table class="series-table"><caption class="sr">{focus} share, leading crop and total tonnes by crop year at {name}</caption>
<thead><tr><th scope="col">Crop year</th><th scope="col">Share</th><th scope="col">Leading crop</th><th scope="col">Total tonnes</th></tr></thead>
<tbody>{timeline(spec, seasons)}</tbody></table></section>
<section id="method"><h2>How to read this record</h2>
<p>These figures measure deliveries to primary elevators reported under the shipping point {name}, {escape(province)}. Several elevators can share one name. These receipts cannot establish local farm production or where the grain was harvested.</p>
<p>In the CSV, filter Province and Station, then group by crop_year and grain. Multiply deliveries_kT by 1,000 to get tonnes. Divide a crop’s deliveries by the sum for that station and year before rounding. Wheat and Amber Durum have separate rows.</p>
<p>Canadian Grain Commission · {year_label(source["edition"])} edition · CSV retrieved {escape(source["retrieved_at"])}</p>
</section>
<nav aria-label="Other station histories"><h2>Other shipping points</h2><ul>{links(config, "../", spec["slug"])}</ul>
<a href="../">All station comparisons</a></nav>'''
    return title, description, body
