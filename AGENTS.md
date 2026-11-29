# Project Agent Notes
- After each request, add an entry to prompts.md: what I asked, what you changed, and whether it worked.
- After each change, create a Git commit before starting the next change.
- After every code change, rerun the validation cases in `spec.md` section 6 (`python -m pytest 02_validation`) and report the results before moving on.
- Add one feature at a time. Do not start the next workflow step until I ask.

## Project

- This is a Python Tkinter desktop port of the Bear River Gages web app (`Benj270/Bear_River_gages_app`). `spec.md` is the source of truth.
- The app starts with `python app.py`.
- Keep calculations (recency, rounding, range mean, medians, extrema, classification) in `bear_river/calcs.py` as pure functions with no Tkinter or network code, so they can be tested offline.
- Keep USGS and NLDI requests in `bear_river/usgs.py`. Use the USGS Water Data OGC API (`api.waterdata.usgs.gov/ogcapi/v1`). Never use the legacy `waterservices.usgs.gov` service.
- Keep the Tkinter interface in `app.py` (and `bear_river/ui_*.py` if it grows). Network requests run in a background thread so the window never freezes.
- List every package the app needs in `requirements.txt` and in the README install steps.

## File Layout

- Keep `app.py`, `requirements.txt`, `AGENTS.md`, `spec.md`, `prompts.md`, and `README.md` at the project root.
- Put notes and sketches in `00_planning/`.
- Put data files (for example, USGS CSV exports) in `01_data/`.
- Put hand calculations and test cases in `02_validation/`.
- Put screenshots and exported results in `03_output/`.

## File Placement Rule

Save every new project file in the folder that matches its purpose. Do not place new work outside the matching root or numbered folder. If a file could belong to more than one category, choose the folder that best describes its primary purpose and keep supporting files with it.
