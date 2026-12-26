"""Exercise the published app at a project subpath in desktop and mobile Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "web/data/grain.json").read_text())
    saskatoon = next(station for station in data["stations"]
                    if station["province"] == "Saskatchewan" and station["name"] == "Saskatoon")
    shots = root / "browser-checks"
    shots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        shutil.copytree(root / "dist", Path(temp) / "prairiegrain")
        server = ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=temp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/prairiegrain/"
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                errors = []
                page = browser.new_page(viewport={"width":1200,"height":820})
                page.on("pageerror",lambda error: errors.append(str(error)))
                page.goto(base)
                page.locator("#comparison").wait_for()
                assert page.locator("#head-a").inner_text() == "Saskatoon"
                if rows := saskatoon["years"][-1]:
                    assert page.locator(".bin-wall .layer").count() > 0
                    assert f'{sum(rows[1::2]) / 1000:,.1f}' in page.locator("#bins").inner_text()
                page.screenshot(path=shots / "desktop.png")
                page.locator("#crop").select_option("Wheat")
                assert page.locator("#grain-rows tr").count() == 1
                page.get_by_text("Share",exact=True).click()
                assert "%" in page.locator("#grain-rows").inner_text()
                page.locator(".history-year").first.click()
                assert page.locator("#year").input_value() == "2006-2007"
                assert "year=2006-2007" in page.url
                page.reload()
                assert page.locator("#crop").input_value() == "Wheat"
                page.locator("#station-a").select_option("Ontario/Emo")
                assert "No row" in page.locator("#bins").inner_text()
                page.set_viewport_size({"width":360,"height":800})
                assert page.locator("#common-note").is_visible()
                last_shared = page.locator("#latest-common").get_attribute("value")
                page.click("#latest-common")
                assert page.locator("#year").input_value() == last_shared
                assert page.locator("#common-note").is_hidden()
                page.click("#swap-stations")
                assert page.locator("#station-b").input_value() == "Ontario/Emo"
                assert "Saskatchewan" in page.locator("#province-slice").inner_text()
                page.click("#see-history")
                assert page.locator("#history-title").evaluate('e=>document.activeElement===e')
                page.click("#previous-year")
                assert page.locator("#year").input_value() == data["years"][data["years"].index(last_shared)-1]
                page.click("#next-year")
                assert page.locator("#year").input_value() == last_shared
                page.click("#back-bins")
                page.click("#restore-all")
                assert page.locator("#crop").input_value() == "all"
                page.get_by_role("button",name="Wheat",exact=True).click()
                assert page.locator("#crop").input_value() == "Wheat"
                assert page.locator("#grain-rows tr").count() == 1
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

                for width in [1280,320]:
                    page.set_viewport_size({"width":width,"height":900})
                    page.goto(base + "?seed=2024-2025#sunflowers")
                    page.wait_for_selector("#seed-flowers svg")
                    assert "86.8%" in page.inner_text("#seed-flowers")
                    assert page.locator("#seed-flowers circle").count() == 202
                    page.click("#seed-mix")
                    assert "19.9%" in page.inner_text("#seed-flowers")
                    assert "100%" in page.inner_text("#seed-flowers")
                    page.reload()
                    page.click("#sunflowers summary")
                    assert "18,331.321" in page.inner_text("#seed-evidence")
                    assert "19.9%" in page.inner_text("#seed-flowers")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.locator("#seed-years button").first.click()
                    assert "No row" in page.inner_text("#seed-flowers")
                    page.click("#seed-first")
                    assert page.input_value("#seed-year") == "2012-2013"
                    page.click("#seed-bins")
                    assert page.input_value("#station-a") == "Manitoba/Winkler"
                    assert page.input_value("#year") == "2012-2013"
                    assert "10.1%" in page.inner_text("#bins")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

                page.set_viewport_size({"width":360,"height":800})
                page.goto(base + "results/bloom-and-brandon/")
                assert page.locator("tbody tr").count() > 0
                page.get_by_role("link",name="Compare these grain bins").click()
                assert page.locator("#head-a").inner_text() == "Bloom"
                page.locator("#station-b").select_option("British Columbia/Dawson Creek")
                assert page.locator("#head-b").inner_text() == "Dawson Creek"
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=shots / "mobile.png")
                page.goto(base + "?a=Saskatchewan%2FMelfort&crop=Canola&year=2024-2025#province-ledger")
                page.locator("#province-count").click()
                assert "%" in page.locator("#province-calculation").inner_text()
                assert page.locator("#province-rows tr").count() > 0
                assert page.locator("#province-rows tr").first.inner_text().split()[0] == "Melfort"
                page.select_option("#station-a","Ontario/Emo")
                assert "Ontario" in page.locator("#province-slice").inner_text()
                page.select_option("#crop","all")
                assert page.locator("#province-ledger").is_hidden()
                histories = json.loads((root / "sources.json").read_text())["histories"]
                for width in [320, 1200]:
                    page.set_viewport_size({"width":width, "height":840})
                    for spec in histories:
                        path = f'results/{spec["slug"]}/'
                        page.goto(base + "results/")
                        page.locator(f'a[href="./{spec["slug"]}/"]').click()
                        assert page.url == base + path
                        assert page.locator(".series-table tbody tr").count() == len(data["years"])
                        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                        assert page.locator('th,td').evaluate_all(
                            'nodes => nodes.every(n => n.scrollWidth <= n.offsetWidth)')
                        if spec == histories[0]:
                            page.screenshot(path=shots / f"history-{width}.png")
                        if width == 320:
                            percent = page.locator(".district strong").inner_text()
                            page.locator(".district a").click()
                            page.locator("#province-ledger").wait_for()
                            assert percent in page.locator("#province-calculation").inner_text()
                        else:
                            page.locator(".reading-card .pair").click()
                        page.locator("#comparison").wait_for()
                        assert page.locator("#head-a").inner_text() == spec["station"]
                        assert page.locator("#head-b").inner_text() == spec["peer"]
                        assert page.locator("#crop").input_value() == spec["crop"]
                        assert page.locator("#year").input_value() == data["years"][-1]
                        assert page.locator("#selected-histories a").first.get_attribute("href") == base + path
                        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert not errors,errors
                browser.close()
        finally:
            server.shutdown()
    print("Passed desktop and mobile comparisons, crop, scale, history, deep linking and missing rows")


if __name__ == "__main__":
    main()
