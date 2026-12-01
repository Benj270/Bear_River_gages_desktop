# Bear River Gages Desktop

A Tkinter desktop viewer for USGS stream gages in the Bear River Basin (HUC 1601).

The application displays a USGS topographic map, recent and historical gages, daily discharge hydrographs, historical replay categories, upstream relationships, comparisons, and exportable results.

## Requirements

- Python 3.11 or newer
- An internet connection for USGS, NLDI, WBD, and map-tile data
- Windows, macOS, or Linux with Tkinter available

Python packages are listed in [requirements.txt](./requirements.txt):

- `requests`
- `pandas`
- `openpyxl`
- `matplotlib`
- `tkintermapview`
- `pytest`

## Install

Open a terminal in this project folder:

```powershell
cd "C:\Users\benra\Documents\cce270\Bear_River_gages_desktop\Bear_River_gages_desktop"
```

Create and activate a virtual environment on Windows:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run the application

From the project folder, with the virtual environment activated:

```powershell
python app.py
```

On Windows, the virtual-environment interpreter can also be called directly:

```powershell
.\.venv\Scripts\python.exe .\app.py
```

The window is titled **Bear River Gage Data**. Network requests run in background threads so the interface remains responsive while data loads.

## Main features

### Map and gage selection

- Displays the HUC 1601 boundary on a USGS Topo basemap.
- Shows recent gages as circles and older/no-recent-reading gages as diamonds.
- Supports map panning and zoom levels 0 through 18.
- Select a gage from the list or by clicking its map marker.
- Toggle historical gages from the map controls.

### Gage details and replay

After selecting a gage, the application loads:

- Site name and USGS site number
- Drainage area and latest discharge
- Local reading time and approval status
- Annual and full-record high/low discharge values
- Daily discharge data and a one-year or selected-year hydrograph
- Mean of valid 15-minute readings for the displayed range

Replay supports a year, date, slider, one-day step, seven-day step, thirty-day step, and play/pause. Marker colors compare the replay-day flow with the long-term median for the same month and day:

- Blue: well below normal
- Green: normal
- Orange: well above normal
- Gray: unavailable or no median

### Comparison and upstream gages

- Compare the selected gage with another loaded Bear River gage.
- View both daily hydrographs on a shared date and cfs scale.
- See primary and comparison window peaks and dates.
- View the NLDI relationship, including upstream/downstream and connected-but-unordered results.
- View loaded upstream gages, drainage-area shares, and incremental areas.

### CSV import

Use **File > Open USGS CSV...** to load a USGS continuous-discharge export. The application reports:

- Site number
- Reading count and valid count
- Provisional and estimated counts
- Time range
- Mean of valid readings
- Difference from the API mean when the selected site matches

The supplied validation CSV is stored at [01_data/USGS-10125900-primary-time-series.csv](./01_data/USGS-10125900-primary-time-series.csv).

### Results export

Use **File > Export results...** after selecting a gage and loading its data.

- `.xlsx` exports contain `Daily flows` and `Summary` sheets.
- `.csv` exports contain the daily series followed by a summary section.
- Summary values include site metadata, range mean, valid 15-minute count, date range, annual extrema, record extrema, and replay results.

## Validation

Run the offline validation suite from the project folder:

```powershell
python -m pytest 02_validation
```

The suite covers recency, rounding, range means, non-finite-value handling, category thresholds, extrema tie handling, CSV import, plotting preparation, and CSV/Excel exports.

For a syntax-only check:

```powershell
python -m compileall -q app.py bear_river 02_validation
```

## Data sources

The app uses:

- USGS Water Data OGC API: `https://api.waterdata.usgs.gov/ogcapi/v1`
- USGS NLDI: `https://api.water.usgs.gov/nldi`
- USGS Watershed Boundary Dataset MapServer
- USGS Topo map tiles

The legacy `waterservices.usgs.gov` service is not used.

## Project layout

```text
app.py                         Tkinter application
bear_river/calcs.py            Pure calculations
bear_river/csv_import.py       USGS CSV import and summaries
bear_river/result_export.py    CSV and Excel export
bear_river/usgs.py             USGS OGC API and NLDI client
01_data/                       Supplied data files
02_validation/                 Offline tests
03_output/                     Screenshots and exported results
spec.md                        Full application specification
prompts.md                     Project change log
```

## Limitations

The desktop version does not include FEMA flood-hazard overlays, upstream reach highlighting, peak-lag/travel-rate analysis, or installer packaging. USGS and NLDI features require an internet connection; CSV import and offline validation do not.
