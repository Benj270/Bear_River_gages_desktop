# Prompt Log

## 2026-11-29

- **Asked:** Diagnose the empty 10092700 hydrograph, default replay to the latest daily date, fit the HUC map on load, remove map zoom buttons, recolor markers after history loads, make the interface scrollable, and rerun validation.
- **Changed:** Fixed pandas conversion by using Series before `isna()`, added hydrograph row-count diagnostics and a plotting regression test, set replay date/slider to the latest valid daily row, deferred HUC fitting until map layout, removed map +/- buttons, recolored the selected marker from its loaded history category, and wrapped the UI in a vertical scrollbar.
- **Worked:** Yes. `python -m pytest 02_validation` passes all 9 tests and all Python files compile.

## 2026-11-29

- **Asked:** Fix hydrograph axes, marker shapes/colors, HUC fitting/boundary, local timestamps, flow rounding, duplicate controls, and unavailable drainage-area display; rerun validation.
- **Changed:** Coerced hydrograph dates/flows with pandas and formatted dates, added unlabeled category-colored circle/diamond icons, fetched and fit the HUC 1601 WBD boundary, displayed Mountain local time with its abbreviation, rounded latest flow, removed duplicate controls, and omitted the drainage-area unit when unavailable.
- **Worked:** Yes. `python -m pytest 02_validation` passes all 8 tests and all Python files compile.

## 2026-11-29

- **Asked:** Document that the project is inside a second folder and explain how to run it from that folder.
- **Changed:** Added the nested-folder layout, inner project-root instructions, Windows install/run commands, and validation command to `README.md`.
- **Worked:** Yes. Documentation was updated; no application code changed.

## 2026-11-29

- **Asked:** Add two-gage comparison, upstream gage table/drainage shares, record-wide extrema, and NLDI relationship display.
- **Changed:** Added comparison selection/overlay and relationship label, upstream gage table with area/share/incremental-area columns, record extrema display from the loaded history, and background NLDI loading.
- **Worked:** Yes. All 8 validation tests pass, the app imports, and Python modules compile.

## 2026-11-29

- **Asked:** Add two-gage comparison, upstream gages/drainage shares, and full NLDI relationship display.
- **Changed:** Updated the NLDI client to the current USGS API host and navigation format, including `UM`/`UT` gage discovery and relationship classification.
- **Worked:** Yes. Live NLDI returned 85 upstream site IDs for 10125900; all 8 offline validation tests still pass.

## 2026-11-29

- **Asked:** Add the actual map, gage markers, embedded hydrograph, and replay controls.
- **Changed:** Replaced the placeholder map with USGS Topo tiles and live markers, embedded a matplotlib daily-discharge chart with toolbar, and added replay slider, step, and play controls.
- **Worked:** Yes. All 8 validation tests pass and Python modules compile.

## 2026-11-29

- **Asked:** Add the missing map/data workflow features and address stale validation case 3.
- **Changed:** Repaired USGS gage normalization to use the API's `monitoring_location_number`/feature ID, changed date filters to OGC `datetime`, and added continuous-to-daily fallback aggregation when a site has no daily records.
- **Worked:** Yes. Live checks found 313 basin gages, resolved site 10125900 with `709.0 mi²`, and returned 8 daily fallback rows for the test week. Offline validation remains 8/8 passing.

## 2026-11-29

- **Asked:** Add feature 2 from `spec.md`.
- **Changed:** Added `File > Export results…` for CSV and Excel output. CSV exports contain daily flows followed by a summary section; Excel exports contain `Daily flows` and `Summary` sheets with units in headers. Export includes gage metadata, range mean/count, date range, extrema, and replay results.
- **Worked:** Yes. Both output formats are covered by tests; all 8 validation tests pass and Python modules compile.

## 2026-11-29

- **Asked:** Add feature 1 from `spec.md`.
- **Changed:** Added `File > Open USGS CSV…`, automatic timestamp/discharge/status-column detection, optional end cutoff, provisional/estimated counts, date range, range mean, site detection, and API mean/difference display when the selected site matches. Feature 2 export remains excluded.
- **Worked:** Yes. The supplied 10125900 file validates as 34,792 valid readings, mean 30.4319691308 cfs, 34,792 provisional, and 22 estimated. All 6 validation tests pass and Python modules compile.

## 2026-11-29

- **Asked:** Continue the first working version without the new CSV/Excel features.
- **Changed:** Completed the interrupted UI reliability fix so background-thread USGS errors are safely captured and displayed.
- **Worked:** Yes. `python -m pytest 02_validation` passes all 5 tests, and the application modules compile successfully. The added CSV/Excel features remain excluded.

## 2026-11-29

- **Asked:** Build the first working version from `spec.md` without the two added CSV/Excel features.
- **Changed:** Added the first Tkinter app, pure calculations, USGS OGC API/NLDI client, offline validation tests, requirements, README, and replay/site-detail workflow. Corrected extrema tie handling after validation exposed the low-flow selection bug. The CSV open/export features remain excluded.
- **Worked:** Yes. `python -m pytest 02_validation` passes all 5 tests, and all Python files compile successfully.

## 2026-11-29

- **Asked:** Commit the changes after each change we make.
- **Changed:** Added the commit-after-each-change rule to `AGENTS.md`; committed this rule together with the previously saved 10125900 CSV and its prompt-log entry.
- **Worked:** Yes. Future changes will be committed separately before the next change begins.

## 2026-11-29

- **Asked:** Supplied the USGS continuous time-series CSV for site 10125900 and the desktop-app specification.
- **Changed:** Saved the supplied export as `01_data/USGS-10125900-primary-time-series.csv` and checked its numeric readings.
- **Worked:** The file contains 34,792 valid readings with a mean of 30.4320 cfs, from 2025-11-29 19:00 UTC through 2026-11-29 18:30 UTC. This does not match validation case 3's older expected window/count/mean (34,784; 29.7189 cfs), so that case needs its expected values refreshed or the original export supplied.

## 2026-11-29

- **Asked:** Port the Bear River Gages web app (`Benj270/Bear_River_gages_app`) to a Tkinter desktop app for the CCE 270 desktop homework (Option A). Start with the spec.
- **Changed:** Created `AGENTS.md` (prompt-log rule, calc/network/UI file split, rerun validation after every change), `spec.md` with the seven sections plus Added features (open a USGS CSV export; export results to CSV/Excel), Platform, and an empty Validation results section, and this log. Chose to leave FEMA overlays, map reach highlighting, and peak-lag timing out of the desktop version.
- **Worked:** Yes for the spec. No app code yet. The USGS API could not be reached from the agent's workspace, so live checks must run on the user's computer.
## 2026-11-30

- **Asked:** Check the desktop app for bugs against `spec.md`, then fix all identified issues.
- **Changed:** Corrected record-extrema exports, continuous-reading range-mean handling, full-record replay medians, year selection, replay step controls, marker category loading with a two-worker limit, marker outlines/legend/zoom controls, comparison peak reporting, upstream ordering/deduplication, timezone fallback handling, pagination, and stale background-result protection. Added regression coverage for record extrema.
- **Worked:** Yes. `python -m pytest 02_validation` passes all 10 tests; `compileall` and workspace diagnostics are clean.
## 2026-11-30

- **Asked:** Fix the remaining verified issues found during the second specification audit.
- **Changed:** Fixed the TkinterMapView zoom API mismatch, refreshed the map when historical gages are toggled, made replay play in seven-day steps with a Pause label, disabled the USGS-page button until selection, mapped USGS timezone abbreviations, ignored non-finite flow values, added connected-but-unordered NLDI classification, and deferred marker-history loading until replay is used.
- **Worked:** Yes. `python -m pytest 02_validation` passes all 11 tests; compilation and workspace diagnostics are clean.
## 2026-11-30

- **Asked:** Create a README for the Bear River Gages desktop app.
- **Changed:** Replaced the short README with setup, run, feature, validation, data-source, project-layout, export, and limitation documentation based on the current application and specification.
- **Worked:** The README now documents the current workflow, including the Windows virtual-environment command used to launch the app.
