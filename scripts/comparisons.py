"""Generate crawlable comparison pages directly from the same delivery snapshot."""
from html import escape
import json
from urllib.parse import urlencode

from stations import links as station_links, profile, tonnes, year_label


def facts(root):
    files = root / "web/data"
    source = json.loads((files / "status.json").read_text())
    data = json.loads((files / "grain.json").read_text())
    config = json.loads((root / "sources.json").read_text())
    return source, data, config


def link_items(config, prefix):
    parts = []
    for pair in config["comparisons"]:
        label = f'{pair["a"]} and {pair["b"]}, {pair["province"]}'
        parts.append(f'<li><a href="{prefix}{escape(pair["slug"])}/">{escape(label)}</a></li>')
    return "".join(parts)


def fill_main(page, snapshot, config):
    first = config["comparisons"][0]
    page = page.replace('id="controls"', 'id="controls" data-first="' +
                        escape(first["province"] + "/" + first["a"]) + '" data-second="' +
                        escape(first["province"] + "/" + first["b"]) + '"')
    if "sunflowers" in config:
        attrs = " ".join(f'data-{key}="{escape(config["sunflowers"][key], quote=True)}"'
                         for key in ("province", "a", "b", "start"))
        page = page.replace('id="sunflowers"', 'id="sunflowers" ' + attrs)
    coverage = (f'The {year_label(snapshot["edition"])} edition includes {snapshot["records"]:,} '
                f'crop, station and year records from {year_label(snapshot["first_year"])} '
                f'through {year_label(snapshot["last_year"])}. Stations in Alberta, Saskatchewan and Manitoba '
                'are joined by the British Columbia and Ontario shipping points that appear in this series. '
                f'CoolCode retrieved the CSV on {snapshot["retrieved_at"]}.')
    if snapshot.get("checked_at"):
        coverage += f' The official publication was last checked on {snapshot["checked_at"][:10]}.'
    values = {"stations":snapshot["stations"], "years":snapshot["years"], "landing":snapshot["landing"],
              "edition":year_label(snapshot["edition"]), "csv":snapshot["source"], "source-note":coverage}
    for tag, val in values.items():
        page = page.replace("<!-- " + tag + " -->", escape(str(val), quote=True))
    page = page.replace("<!-- history-links -->", station_links(config, "./results/"))
    return page.replace("<!-- result-links -->", link_items(config, "./results/"))


def dataset(source):
    return {"@type":"Dataset", "@id":source["landing"] + "#deliveries-" + source["edition"],
            "name":"Grain Deliveries at Prairie Points, " + year_label(source["edition"]) + " edition",
            "description":"Canadian primary-elevator shipping-point deliveries by grain, station and crop year.",
            "url":source["landing"], "creator":{"@type":"Organization","name":source["publisher"]},
            "distribution":{"@type":"DataDownload","contentUrl":source["source"],"encodingFormat":"text/csv"}}


def result_html(tool, title, description, body, url, home, source, station=False):
    canonical = "https://coolcode.ca" + url
    graph = {"@context":"https://schema.org", "@graph":[{"@type":"WebPage", "@id":canonical,
             "name":title, "description":description, "url":canonical,
             "about":{"@id":dataset(source)["@id"]}}, dataset(source)]}
    encoded = json.dumps(graph, ensure_ascii=False).replace("<","\\u003c")
    if station:
        banner = f"""<div class="field-title"><div><small>{year_label(source['first_year'])} to {year_label(source['last_year'])} · By crop</small>
<h1>{escape(title)}</h1></div><img src="{home}harvest.svg" width="630" height="300" alt=""></div>"""
    else:
        banner = f'<h1>{escape(title)}</h1>'
    return f"""<!doctype html><html lang="en-CA"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · Prairie Grain</title>
<meta name="description" content="{escape(description)}"><link rel="canonical" href="{escape(canonical)}">
<meta property="og:title" content="{escape(title)} · Prairie Grain"><meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{escape(canonical)}"><link rel="icon" type="image/svg+xml" href="{home}mark.svg"><link rel="stylesheet" href="{home}style.css">
<script type="application/ld+json">{encoded}</script><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head>
<body data-tool-id="{escape(tool['id'])}"><header><a href="https://coolcode.ca/">← CoolCode.ca</a><a href="{home}">Prairie Grain</a></header>
<main class="article{' field-report' if station else ''}">{banner}<p>{escape(description)}</p>
<p data-coolcode-commitments><small>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></small></p>
{body}<p>Source · <a href="{escape(source['landing'])}">Canadian Grain Commission, Grain Deliveries at Prairie Points</a> · <a href="{escape(source['source'])}">Original CSV</a>.</p></main>
<footer><a href="{home}">All shipping points</a> · <a href="https://coolcode.ca/report/?tool={escape(tool['id'])}">Report an issue</a></footer></body></html>"""


def build_results(stage, tool, data, source, config):
    points = {(s["province"], s["name"]): s for s in data["stations"]}
    directory = stage / "results"
    directory.mkdir()
    title = "Grain deliveries by shipping point"
    description = "Compare grain deliveries at primary elevators in British Columbia, Alberta, Saskatchewan and Manitoba. Follow the crop mix at individual shipping points over time."
    root_url = tool["url"] + "results/"
    urls = [tool["url"], root_url]
    body = '<h2>Shipping point histories</h2><ul>' + station_links(config, "./") + '</ul>'
    body += '<h2>Compare two shipping points</h2><ul>' + link_items(config, "./") + '</ul><p>Each comparison opens at the latest crop year with recorded deliveries at both shipping points. Use the grain bins to choose another crop year or shipping point.</p>'
    (directory / "index.html").write_text(result_html(tool,title,description,body,root_url,"../",source))
    for pair in config["comparisons"]:
        place, name_a, name_b = pair["province"], pair["a"], pair["b"]
        if not all((place, name) in points for name in [name_a, name_b]):
            raise ValueError("Unknown comparison shipping point")
        common = next(((year, rows_a, rows_b) for year, rows_a, rows_b in reversed(list(
            zip(data["years"], points[place, name_a]["years"], points[place, name_b]["years"])))
                       if rows_a and rows_b), None)
        if common is None:
            raise ValueError(f"No year with records at both {name_a} and {name_b}")
        year, rows_a, rows_b = common
        a, b = dict(zip(rows_a[::2], rows_a[1::2])), dict(zip(rows_b[::2], rows_b[1::2]))
        total_a, total_b = sum(a.values()), sum(b.values())
        grain_ids = sorted(a.keys() | b.keys(), key=lambda i: -a.get(i, 0) - b.get(i, 0))
        title = f"{name_a} and {name_b} grain deliveries"
        description = (f'{place} shipping-point records show {total_a / 1000:,.0f} tonnes delivered at '
                       f'{name_a} and {total_b / 1000:,.0f} tonnes at {name_b} in {year_label(year)}.')
        query = urlencode({"a":place + "/" + name_a, "b":place + "/" + name_b, "year":year})
        table = "".join(f'<tr><th scope="row">{escape(data["crops"][i])}</th><td>{tonnes(a.get(i))}</td><td>{tonnes(b.get(i))}</td></tr>' for i in grain_ids)
        body = f"""<p><a class="action" href="../../?{escape(query)}">Compare these grain bins →</a></p>
<h2>Deliveries in {year_label(year)}</h2><table><caption>Reported deliveries, tonnes</caption>
<thead><tr><th scope="col">Crop</th><th scope="col">{escape(name_a)}</th><th scope="col">{escape(name_b)}</th></tr></thead>
<tbody>{table}</tbody></table><p>Each station total sums the listed crop records before rounding. “No row” marks a crop without a record at that station. Wheat and Amber Durum follow the source’s separate categories.</p>
<p><a href="../">More station comparisons</a></p>"""
        out = directory / pair["slug"]
        out.mkdir()
        url = root_url + pair["slug"] + "/"
        (out / "index.html").write_text(result_html(tool,title,description,body,url,"../../",source))
        urls.append(url)
    published = set()
    for spec in config["histories"]:
        key = (spec["province"], spec["station"])
        if key in published:
            raise ValueError(f"Duplicate station history {key}")
        published.add(key)
        title, description, body = profile(spec, data, points, source, config)
        out = directory / spec["slug"]
        if out.exists():
            raise ValueError("Station path collides with an existing result")
        out.mkdir()
        url = root_url + spec["slug"] + "/"
        page = result_html(tool, title, description, body, url, "../../", source, station=True)
        (out / "index.html").write_text(page, encoding="utf-8")
        urls.append(url)
    items = "".join("<url><loc>https://coolcode.ca" + escape(url) + "</loc></url>" for url in urls)
    (stage / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + items + "</urlset>\n")
