# Bear River Gages Desktop

Tkinter desktop viewer for USGS stream gages in the Bear River Basin (HUC 1601).

## Run

Install Python 3.11 or newer and the packages in `requirements.txt`, then run:

```text
python app.py
```

The first version includes the core calculations, USGS OGC API loading, recent/historical gage filtering, site details, replay classification, annual extrema, an official USGS page link, and feature 1: opening and summarizing a USGS continuous-discharge CSV. Feature 2, exporting results to CSV or Excel, is not included.

## Validate

```text
python -m pytest 02_validation
```

