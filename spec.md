# Bear River Gages Desktop App Specification

This is a Tkinter desktop port of the Bear River Gages web app (`Benj270/Bear_River_gages_app`, Option A). It keeps the web app's data sources, calculation rules, and units, and it adds two features that a desktop Python app does well (section 8).

## 1. Purpose

The app is a desktop map and data viewer of USGS stream gages in the Bear River Basin (hydrologic unit 1601) for residents, researchers, water managers, and students who want to understand recent and historical streamflow.

It will:
- Show the Bear River Basin (HUC 1601) boundary on a USGS topographic basemap.
- Show USGS stream gages with recent discharge observations, and optionally gages with no recent observation.
- Display a selected gage's name, site number, drainage area, latest flow, observation date and time, USGS page link, and one-year daily-flow hydrograph.
- Show the mean of valid 15-minute continuous readings over the displayed hydrograph range.
- Color gage markers by flow relative to the long-term median for the selected date, with a year and date replay.
- Show annual and record high and low flows for the selected gage.
- Compare daily hydrographs from two gages on one chart.
- List upstream gages and their drainage-area shares for the selected gage, using USGS NLDI.
- **New in the desktop version:** open a USGS CSV export from disk to calculate and check its mean, and export the selected gage's data and results to CSV or Excel (section 8).

Data sources are the USGS Watershed Boundary Dataset (HUC 1601), the USGS Water Data OGC API (`https://api.waterdata.usgs.gov/ogcapi/v1`), and USGS NLDI. The legacy `waterservices.usgs.gov` service is being shut down during 2026–27 and must not be used.

## 2. Inputs

| Control | Purpose | Values and units | Default | Range or rule |
|---|---|---|---:|---|
| Map pan and zoom | Move and scale the map | Mouse drag, mouse wheel, `+`/`-` buttons | Fit to HUC 1601 | Zoom levels 0–18 |
| Historical gages checkbox | Include sites with no discharge reading in the last 7 days | On or off | Off | A data-recency rule, not an official station status |
| Gage marker or gage list row | Select the primary gage | USGS site number | None selected | One primary gage at a time |
| Open USGS page button | Open the gage's official USGS page in the web browser | URL | Disabled until a gage is selected | Uses Python `webbrowser` |
| Year control | Choose the replay year | Four-digit year | Current year | Earliest year with daily data through the current year |
| Date slider | Choose the replay date | Calendar date | Latest complete date with data | Jan. 1 – Dec. 31 (current year ends today) |
| Play/pause and step | Advance the replay | 1, 7, or 30 days per step | Paused, 7 days | Mar. 1 – Jul. 31, capped at today |
| Compare button | Pick a second gage for the comparison chart | USGS site number | Off | Keeps the primary gage selected |
| Exit comparison button | Clear the second gage | Button | Disabled until comparing | Keeps the primary gage |
| File > Open USGS CSV… | Load a USGS continuous-discharge CSV export (feature 1) | `.csv` file | None | See section 8.1 |
| File > Export results… | Save the selected gage's data and results (feature 2) | `.csv` or `.xlsx` | Disabled until a gage is loaded | See section 8.2 |

All discharge is in cubic feet per second (cfs). Drainage area is in square miles (mi²). Gage height is in feet (ft) and is never treated as discharge. No unit conversion is required.

## 3. Calculations

All calculation rules below are the same as the web app spec, sections 3.1–3.6, 3.9, 3.10, and 3.12. They live in `bear_river/calcs.py` as pure functions so they can be tested without the network or a window.

### 3.1 Basin and gage data

- Basin boundary: HUC 1601 from the USGS Watershed Boundary Dataset (WBD MapServer layer 2).
- Gages: OGC API `monitoring-locations` with `hydrologic_unit_code=1601`, `site_type_code=ST`, `agency_code=USGS`. Latest discharge: `latest-continuous` with `parameter_code=00060`, `statistic_id=00011`. Join on `monitoring_location_id`. Follow pagination links.
- Selected gage: `daily` (`00060`, `00003`) and `continuous` (`00060`, `00011`) for the displayed range.

### 3.2 Variables

| Variable | Meaning | Units |
|---|---|---|
| `site_no` | USGS gage identifier | None |
| `drainage_area` | Area contributing to the gage | mi² |
| `flow` | Discharge | cfs |
| `reading_time` | Observation date and time | ISO 8601 |
| `age_days` | Page-load time minus latest reading time | days |
| `daily_flow` | Mean daily discharge | cfs |
| `continuous_flow` | 15-minute discharge reading | cfs |
| `range_mean_flow` | Mean of valid continuous readings in the displayed range | cfs |
| `valid_sample_count` | Number of readings in the range mean | readings |
| `median_for_date` | Median of all valid daily flows for that month and day | cfs |
| `drainage_share` | Upstream area / selected area × 100 | % |
| `incremental_area` | Downstream area − upstream area for consecutive gages | mi² |

### 3.3 Recent-gage rule

`age_days = (load_time − latest_reading_time) / 86,400 s`. A gage is recent when `age_days <= 7`. A gage with no latest reading is not recent.

### 3.4 Hydrograph and range mean

- The hydrograph plots mean daily discharge, oldest to newest, for the selected year (Jan. 1 through the latest returned value), or the trailing 365 days before replay data loads.
- `range_mean_flow = sum(valid continuous_flow) / count(valid continuous_flow)` over the same inclusive dates. This is an unweighted mean of 15-minute readings, labeled "Mean of 15-minute readings," with the date range and valid count shown.
- Null or invalid readings are excluded from both sum and count, never treated as zero. Provisional and `ESTIMATED` readings are included.
- If there are no valid continuous readings, show "No data available"; never substitute the daily mean.

### 3.5 Gage height and unavailable readings

Same as the web spec 3.5: gage height (ft) is labeled separately and never used as discharge. A prior valid reading may be shown only with its historical date.

### 3.6 Display rounding

- Latest and daily flow: 1 decimal place. Range mean: 4 decimal places. Drainage area: 1 decimal place.
- Calculations keep full API precision.
- Timestamps display in the gage's local time zone with its abbreviation.

### 3.7 Historical replay and flow category

- The median for a date uses all valid daily flows for the same month and day in the gage's record. Feb. 29 falls back to Feb. 28 when no Feb. 29 values exist.
- Category: well below normal `flow < 0.75 × median`; normal `0.75 × median <= flow <= 1.25 × median`; well above normal `flow > 1.25 × median`.
- Colors: blue `#2F80ED`, green `#2E7D32`, orange `#D97706`, gray `#8A8A8A` (no data or no median).
- Gage histories load on demand in a background thread, at most two requests at a time, and are cached for the session.

### 3.8 Annual and record extrema

Highest and lowest valid daily flow for the selected year and for the whole record, with dates. Ties use the earliest date. Missing values are excluded.

### 3.9 Two-gage comparison

Both daily hydrographs are plotted on one shared date axis and cfs scale, labeled by name and site number, each with its window peak and date. The panel reports the NLDI relationship (ordered, connected but unordered, unavailable). Peak-lag timing and travel rate are out of scope for the desktop version (section 7).

### 3.10 Upstream gages

Upstream gages come from NLDI `UM` and `UT` site navigation from the selected site, filtered to the loaded HUC 1601 gages. `drainage_share` and `incremental_area` follow the web spec 3.12 rules. Shares are never summed and are not flow contribution.

## 4. Outputs

### 4.1 Map

- USGS Topo basemap tiles with the HUC 1601 boundary.
- Recent gages as circles and historical-toggle gages as diamonds, filled by flow category.
- The selected gage has a heavier black outline; upstream gages have a black outline; the comparison gage has a brown outline.
- A legend for marker shapes, colors, and outlines.

### 4.2 Selected-gage panel

Gage name, site number, drainage area (mi²), latest flow (cfs), reading date and time, approval status, and an "Open USGS page" button. Missing values are labeled, not left blank.

### 4.3 Hydrograph

An embedded matplotlib chart of mean daily discharge (cfs) vs. date with the standard navigation toolbar (pan, zoom, save image), a vertical marker at the replay date, and the range mean with its date range and valid count below it.

### 4.4 Replay and extrema

Replay date, year, flow for the date, median for the date, category label, and annual and record high/low flows with dates.

### 4.5 Comparison and upstream panels

The comparison chart and summary (section 3.9) and the upstream gage table with name, site number, drainage area, cumulative share, and incremental area when valid.

### 4.6 Status bar

A status bar shows loading, success, empty, and error states, for example "Loading recent gages…", "X recent gages found", "No daily flow data available", "USGS data is unavailable", "River connection unavailable." A failed request never closes the app or clears data that already loaded.

## 5. Look and feel

- Window title and heading: **"Bear River Gage Data"**, with a one-line basin description.
- Map on the left, scrollable gage panel on the right, replay controls under the map, status bar at the bottom. Default size 1280 × 800; the map and chart resize with the window.
- Restrained colors, consistent spacing, clear labels, and units on every number.
- The window stays responsive while data loads.

## 6. Validation

Run all cases with `python -m pytest 02_validation` after every change. Record results in section 9.

| # | Case | Exact input | Expected output | Source of expected value |
|---|---|---|---|---|
| 1 | Recency and rounding (hand calc) | Load time 2026-01-15 12:00 UTC; latest reading 2026-01-10 12:00 UTC; area 1,234.56 mi²; flow 345.678 cfs | `age_days = 5`, recent (circle); shows `1234.6 mi²` and `345.7 cfs` | Hand calculation (web app spec section 6) |
| 2 | Range mean, missing value (hand calc) | Continuous readings 100, 125, 150 cfs and one missing | Mean `125.0000 cfs` from `3` valid readings | Hand calculation |
| 3 | USGS CSV annual mean, site 10125900 (feature 1) | Supplied `01_data/USGS-10125900-primary-time-series.csv`, Nov. 29, 2025 12:00 UTC through Nov. 29, 2026 18:30 UTC | `34,792` valid readings; mean `30.4320 cfs`; `34,792` provisional; `22` estimated | Recomputed from the supplied CSV with pandas; invalid numeric readings excluded |
| 4 | Live drainage areas | Select 10109000, 10011500, 10125900 | `214.0`, `172.0`, `709.0 mi²` | USGS site metadata (checked Nov. 23, 2026) |
| 5 | Proportionality (property check) | Multiply every continuous reading in case 2 by 2 | Mean doubles to `250.0000 cfs`; count stays `3` | Property: the mean scales linearly |
| 6 | Category thresholds (property check) | Median 100 cfs; flows 75, 125, 74, 126 cfs | normal, normal, well below, well above | Web app spec section 3.9 boundary rules |

Case 3 needs the 10125900 CSV saved in `01_data/`. Case 4 needs an internet connection; cases 1–3, 5, and 6 run offline. At least one case is also confirmed by hand in the running app.

## 7. Out of scope

Everything in the web app's out-of-scope list still applies. In addition, the desktop version does not include:
- FEMA NFHL flood-hazard and infrastructure overlays.
- Upstream reach (flowline) highlighting on the map; upstream gages are listed and outlined only.
- Observed 15-minute peak-lag timing, river distance, and travel rate between two gages.
- Packaging as an installer or `.exe`.

## 8. Added features (Option A)

### 8.1 Feature 1 — Open a USGS CSV export

File > Open USGS CSV… reads a USGS continuous-discharge export with pandas. The app finds the timestamp, discharge, and approval/qualifier columns, lets the user set an optional end cutoff, and reports the reading count, provisional and estimated counts, date range, and the range mean using the same rule as section 3.4. When the file's site is loaded from the API, the app shows the CSV mean next to the API mean and their difference.

### 8.2 Feature 2 — Export results to CSV or Excel

File > Export results… saves the selected gage's daily series and a summary (site, name, drainage area, latest flow and time, range mean, valid count, date range, annual and record extrema, replay-date category) to `.csv` or a two-sheet `.xlsx` (`Daily flows`, `Summary`), with units in every column header.

## 9. Platform

- Python 3.11 or newer on Windows, macOS, or Linux.
- Interface: Tkinter (standard library), started with `python app.py`.
- Packages: `requests`, `pandas`, `openpyxl`, `matplotlib`, and `tkintermapview` (map tiles and markers).
- Needs an internet connection for USGS and NLDI data; feature 1 and the offline validation cases work without one.

## 10. Validation results

- **Offline validation, 2026-11-30:** `python -m pytest 02_validation` — 11 passed. Cases 1, 2, 3, 5, and 6 are covered by automated tests; feature 2 CSV/Excel output, full-record export extrema, and non-finite-value handling are also covered.
- **Case 3, 2026-11-29:** The supplied CSV contains 34,792 valid readings with mean 30.4319691308 cfs, 34,792 provisional readings, and 22 estimated readings. This replaces the older 34,784 / 29.7189 expectation.
- **Case 4, 2026-11-29:** Live USGS OGC API metadata returned drainage areas of 214.0 mi² for 10109000, 172.0 mi² for 10011500, and 709.0 mi² for 10125900.
- **Live smoke checks, 2026-11-29:** USGS API reachable; 313 HUC 1601 gages loaded; site 10125900 resolved with coordinates; continuous data produced daily fallback rows; NLDI returned 85 upstream site IDs. The GUI should still be launched locally with `python app.py` for a window/display check.
