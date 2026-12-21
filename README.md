# Prairie Grain

[Compare grain deliveries](https://coolcode.ca/prairiegrain/) at the shipping points published in the Canadian Grain Commission’s *Grain Deliveries at Prairie Points* series.

<!-- coolcode:guide -->
Choose two stations, then change the crop year or isolate a crop. Switch the grain bins from tonnes to shares to compare the crop mix at differently sized shipping points. Select a year in the history chart to inspect its records. The address preserves the comparison. Curated station pages include a table and source links that work without JavaScript.
<!-- /coolcode:guide -->

The app gives the current saved edition, row count and crop years beside its sources. The inaugural 2024–25 snapshot contained 22,466 station–crop–year observations for 19 crop years from 2006–07 through 2024–25. Geographic coverage follows the shipping points in the chosen edition. No station coordinates or estimated farm production enter the comparison.

The source reports kilotonnes. The importer converts decimal values to integer kilograms without rounding. The browser sums those original quantities before displaying tonnes to one decimal place, with positive values below 0.1 tonne labelled accordingly. Each grain-bin share uses all published crops at that station and year as its denominator. Choosing an individual crop also opens a provincial ledger for the first station’s province. The ledger sums that crop across all reporting shipping points for the chosen year and divides the station’s deliveries by that total. Expand the rows to see each original kilotonne value and its tonne conversion. Shared single-crop links can end in `#province-ledger` to open the calculation. An unreported crop or year is shown as missing. Identical station labels differing only in case are grouped within their province.

## Find a comparable crop year

Select a name in Crop breakdown to isolate that crop. **Latest shared year** finds
the last year with a reported value for each selected station and crop. A zero
counts as a reported value. For shares, each station also needs positive total
deliveries that year. With All crops selected, the stations may report different
crop mixes. **Swap stations** changes which station sets the province in the
single-crop ledger. **Crop history** shows both readings for the selected year.
Use Earlier and Later to step through records without aiming at narrow bars.

## Expand or customize

The [publication index](https://www.canada.ca/en/grain-commission/services/statistics/grain-deliveries-prairie-points.html) identifies the newest CSV. Each edition can repeat years from earlier editions. The importer uses one complete edition to avoid double-counting. The snapshot and SHA-256 digest are versioned in Git. The first configured pair supplies the opening comparison. Add curated pairs to the comparisons array in [sources.json](sources.json) using names from the snapshot and a unique path slug. The controls include all stations, crops and years in the file independently of the presets.

GitHub Actions checks the publication and its latest CSV on the 18th of each month at 09:23 UTC. Run **Check Canadian Grain Commission deliveries** in Actions for an immediate check. If Canada.ca cannot be reached, the collector can check the Grain Commission’s own publication and its linked CSV. The status records the publication actually checked and the time separately from the saved CSV date. An alternate edition older than one already seen, schema changes, missing historical years and failed validation preserve the last publication.

Run the following on a machine with Python 3 and Node.js:

```sh
python3 scripts/import_grain.py --latest
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium
python3 tests/browser_smoke.py
python3 -m http.server --directory dist
```

To replay an edition, set its exact publisher CSV URL and crop year in `sources.json`. Run `python3 scripts/import_grain.py --csv FILE --retrieved YYYY-MM-DD` with the actual date on which you retrieved the file. Review the snapshot, count and coverage changes before committing. The build runs offline from the committed snapshot and creates the canonical comparison pages and project sitemap. Push the tested release to main for the existing GitHub Actions Pages workflow. Check the deployment and the linked comparison pages. Filters run locally. Only the selected values in the page address are included when you share that address.
