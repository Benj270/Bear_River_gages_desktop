# Bear River Gages Desktop

Tkinter desktop viewer for USGS stream gages in the Bear River Basin (HUC 1601).

## Run

Install Python 3.11 or newer and the packages in `requirements.txt`, then run:

```text
python app.py
```

The first version includes the core calculations, USGS OGC API loading, recent/historical gage filtering, site details, replay classification, annual extrema, and an official USGS page link. The two added CSV/Excel features from section 8 are intentionally not included in this version.

## Validate

```text
python -m pytest 02_validation
```

