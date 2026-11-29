# Bear River Gages Desktop

Tkinter desktop viewer for USGS stream gages in the Bear River Basin (HUC 1601).

## Project location

The downloaded project currently has an outer folder containing the actual project folder:

```text
C:\Users\benra\Documents\cce270\Bear_River_gages_desktop\
└── Bear_River_gages_desktop\   <- project root
```

The inner `Bear_River_gages_desktop` folder is the one that contains `app.py`, `requirements.txt`, `bear_river`, and `02_validation`. Open this inner folder in VS Code, or change into it in PowerShell before running commands:

```powershell
cd "C:\Users\benra\Documents\cce270\Bear_River_gages_desktop\Bear_River_gages_desktop"
```

## Install and run

Install Python 3.11 or newer, install the packages, and start the app:

```powershell
python -m pip install -r requirements.txt
python app.py
```

On Windows, if `python` is not recognized, use the Python launcher instead:

```powershell
py -m pip install -r requirements.txt
py app.py
```

The app includes the core calculations, USGS OGC API loading, recent/historical gage filtering, site details, replay classification, annual extrema, an official USGS page link, feature 1 (opening and summarizing a USGS continuous-discharge CSV), and feature 2 (exporting selected-gage results to CSV or Excel).

## Validate

Run this from the same inner project folder:

```powershell
python -m pytest 02_validation
```

