"""Import and summarize USGS continuous-discharge CSV exports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

from bear_river.calcs import range_mean


class CsvImportError(ValueError):
    """Raised when a CSV does not contain the required USGS fields."""


@dataclass(frozen=True)
class CsvSummary:
    site_no: Optional[str]
    reading_count: int
    valid_sample_count: int
    mean_flow: Optional[float]
    provisional_count: int
    estimated_count: int
    start_time: Optional[datetime]
    end_time: Optional[datetime]


def summarize_usgs_csv(path: str | Path, end_cutoff: datetime | None = None) -> CsvSummary:
    frame = pd.read_csv(path)
    timestamp_column = _find_column(frame, ("time", "timestamp", "datetime", "date"))
    flow_column = _find_column(frame, ("value", "flow", "discharge"))
    if timestamp_column is None or flow_column is None:
        raise CsvImportError("CSV must contain timestamp and discharge/value columns.")

    timestamps = pd.to_datetime(frame[timestamp_column], errors="coerce", utc=True)
    flows = pd.to_numeric(frame[flow_column], errors="coerce")
    valid = timestamps.notna() & flows.notna()
    if end_cutoff is not None:
        cutoff = pd.Timestamp(end_cutoff)
        if cutoff.tzinfo is None:
            cutoff = cutoff.tz_localize("UTC")
        else:
            cutoff = cutoff.tz_convert("UTC")
        valid &= timestamps <= cutoff

    filtered_times = timestamps[valid]
    filtered_flows = flows[valid]
    mean_flow, valid_count = range_mean(filtered_flows.tolist())
    status_text = _status_text(frame, valid)
    return CsvSummary(
        site_no=_site_number(frame),
        reading_count=int(valid.sum()),
        valid_sample_count=valid_count,
        mean_flow=mean_flow,
        provisional_count=int(status_text.str.contains("PROVISIONAL", na=False).sum()),
        estimated_count=int(status_text.str.contains("ESTIMATED", na=False).sum()),
        start_time=filtered_times.min().to_pydatetime() if not filtered_times.empty else None,
        end_time=filtered_times.max().to_pydatetime() if not filtered_times.empty else None,
    )


def _find_column(frame: pd.DataFrame, names: tuple[str, ...]) -> str | None:
    columns = {str(column).strip().lower(): str(column) for column in frame.columns}
    for name in names:
        if name in columns:
            return columns[name]
    return None


def _status_text(frame: pd.DataFrame, valid: pd.Series) -> pd.Series:
    values = []
    for name in ("approval_status", "approval", "status", "qualifier", "qualifiers"):
        column = _find_column(frame, (name,))
        if column:
            values.append(frame.loc[valid, column].fillna("").astype(str))
    if not values:
        return pd.Series("", index=frame.index[valid])
    return values[0].str.cat(values[1:], sep=" ").str.upper()


def _site_number(frame: pd.DataFrame) -> str | None:
    column = _find_column(frame, ("monitoring_location_id", "site_no", "site_number"))
    if column is None or frame.empty:
        return None
    value = str(frame[column].dropna().iloc[0])
    return value.removeprefix("USGS-") if value else None

