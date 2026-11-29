"""Export selected-gage daily data and summary results."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

import pandas as pd

from bear_river.calcs import extrema, range_mean


class ExportError(ValueError):
    """Raised when an export path or dataset is invalid."""


def export_results(
    path: str | Path,
    *,
    site: Mapping[str, Any],
    daily_rows: Iterable[Mapping[str, Any]],
    continuous_mean: float | None = None,
    continuous_count: int = 0,
    replay_date: date | None = None,
    replay_flow: float | None = None,
    replay_median: float | None = None,
    replay_category: str | None = None,
) -> None:
    destination = Path(path)
    rows = list(daily_rows)
    daily = pd.DataFrame(rows)
    if daily.empty:
        daily = pd.DataFrame(columns=["date", "flow"])
    daily = daily.rename(columns={"date": "Date (local)", "flow": "Daily flow (cfs)"})
    daily = daily[[column for column in ("Date (local)", "Daily flow (cfs)") if column in daily.columns]]
    if continuous_mean is None:
        continuous_mean, continuous_count = range_mean(daily.get("Daily flow (cfs)", []).tolist())
    annual_high, annual_high_date = extrema(rows, True)
    annual_low, annual_low_date = extrema(rows, False)
    summary = pd.DataFrame(
        [
            ("Site number", site.get("site_no")),
            ("Gage name", site.get("name")),
            ("Drainage area (mi²)", site.get("drainage_area")),
            ("Latest flow (cfs)", site.get("flow")),
            ("Latest reading time", site.get("time")),
            ("Range mean (cfs)", continuous_mean),
            ("Valid 15-minute readings", continuous_count),
            ("Daily date range", _date_range(daily)),
            ("Annual high (cfs)", annual_high),
            ("Annual high date", annual_high_date),
            ("Record high (cfs)", annual_high),
            ("Record high date", annual_high_date),
            ("Annual low (cfs)", annual_low),
            ("Annual low date", annual_low_date),
            ("Record low (cfs)", annual_low),
            ("Record low date", annual_low_date),
            ("Replay date", replay_date),
            ("Replay flow (cfs)", replay_flow),
            ("Replay median (cfs)", replay_median),
            ("Replay category", replay_category),
        ],
        columns=["Metric", "Value"],
    )
    if destination.suffix.lower() == ".xlsx":
        with pd.ExcelWriter(destination, engine="openpyxl") as writer:
            daily.to_excel(writer, sheet_name="Daily flows", index=False)
            summary.to_excel(writer, sheet_name="Summary", index=False)
    elif destination.suffix.lower() == ".csv":
        daily.to_csv(destination, index=False)
        with destination.open("a", encoding="utf-8", newline="") as handle:
            handle.write("\nSummary\n")
            summary.to_csv(handle, index=False)
    else:
        raise ExportError("Choose a .csv or .xlsx export path.")


def _date_range(daily: pd.DataFrame) -> str | None:
    if "Date (local)" not in daily or daily.empty:
        return None
    values = daily["Date (local)"].dropna().astype(str)
    return f"{values.min()} through {values.max()}" if not values.empty else None

