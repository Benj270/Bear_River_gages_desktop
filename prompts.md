# Prompt Log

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
