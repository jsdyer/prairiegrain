# Prairie Grain

[Compare grain deliveries](https://coolcode.ca/prairiegrain/) at the shipping points published in the Canadian Grain Commission’s *Grain Deliveries at Prairie Points* series.

<!-- coolcode:guide -->
Choose two stations, then change the crop year or isolate a crop. Switch the grain bins from tonnes to shares to compare the crop mix at differently sized shipping points. Select a year in the history chart to inspect its records. The address preserves the comparison. Curated station pages include a table and source links that work without JavaScript.
<!-- /coolcode:guide -->

The bundled 2024–25 CSV contains 22,466 station–crop–year observations for 19 crop years (2006–07 through 2024–25). It lists 347 province/station pairs in Alberta, Saskatchewan, Manitoba, British Columbia and Ontario. Geographic coverage follows the shipping points that appear in that publication. No station coordinates or estimated farm production enter the comparison.

The source reports kilotonnes. The importer converts decimal values to integer kilograms without rounding. The browser sums those original quantities before displaying tonnes to one decimal place, with positive values below 0.1 tonne labelled accordingly. Each grain-bin share uses all published crops at that station and year as its denominator. Choosing an individual crop also opens a provincial ledger for the first station’s province. The ledger sums that crop across all reporting shipping points for the chosen year and divides the station’s deliveries by that total. Expand the rows to see each original kilotonne value and its tonne conversion. Shared single-crop links can end in `#province-ledger` to open the calculation. An unreported crop or year is shown as missing. Identical station labels differing only in case are grouped within their province.

## Expand or customize

Edit the edition and exact publisher CSV URL in [sources.json](sources.json) after checking the [publication index](https://www.canada.ca/en/grain-commission/services/statistics/grain-deliveries-prairie-points.html). Each edition can repeat years from earlier editions. Import a single reviewed edition to avoid double-counting. The snapshot and SHA-256 digest are versioned in Git. The first configured pair supplies the opening comparison. Add curated pairs to the comparisons array using names from the snapshot and a unique path slug. The controls include all stations, crops and years in the file independently of the presets.

Run the following on a machine with Python 3 and Node.js:

```sh
python3 scripts/import_grain.py
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium
python3 tests/browser_smoke.py
python3 -m http.server --directory dist
```

A downloaded CSV can be imported with `python3 scripts/import_grain.py --csv FILE --retrieved YYYY-MM-DD`; use the date it was retrieved. Review the snapshot, count and coverage changes before committing. The build runs offline from the committed snapshot and creates the canonical comparison pages and project sitemap. Push the tested release to main for the existing GitHub Actions Pages workflow. Check the deployment and the linked comparison pages. Filters run locally. Only the selected values in the page address are included when you share that address.
