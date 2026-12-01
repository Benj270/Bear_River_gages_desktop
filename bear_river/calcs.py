"""Pure calculations used by the Bear River gages application."""

from __future__ import annotations

from datetime import date, datetime, timezone
import math
from statistics import median
from typing import Iterable, Mapping, Optional


def recency_age_days(load_time: datetime, reading_time: Optional[datetime]) -> Optional[float]:
    if reading_time is None:
        return None
    load = _utc(load_time)
    reading = _utc(reading_time)
    return (load - reading).total_seconds() / 86400


def is_recent(age_days: Optional[float], max_days: float = 7) -> bool:
    return age_days is not None and age_days <= max_days


def range_mean(values: Iterable[object]) -> tuple[Optional[float], int]:
    valid = []
    for value in values:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            valid.append(number)
    return (sum(valid) / len(valid), len(valid)) if valid else (None, 0)


def classify_flow(flow: Optional[float], median_flow: Optional[float]) -> str:
    if flow is None or median_flow is None or median_flow <= 0:
        return "no data"
    if flow < 0.75 * median_flow:
        return "well below normal"
    if flow > 1.25 * median_flow:
        return "well above normal"
    return "normal"


def median_for_date(rows: Iterable[Mapping[str, object]], target: date) -> Optional[float]:
    values = []
    for row in rows:
        row_date = _as_date(row.get("date"))
        if row_date and row_date.month == target.month and row_date.day == target.day:
            try:
                value = float(row.get("flow"))
            except (TypeError, ValueError):
                continue
            if value == value:
                values.append(value)
    if not values and target.month == 2 and target.day == 29:
        return median_for_date(rows, date(target.year, 2, 28))
    return median(values) if values else None


def extrema(rows: Iterable[Mapping[str, object]], highest: bool) -> tuple[Optional[float], Optional[date]]:
    valid = []
    for row in rows:
        row_date = _as_date(row.get("date"))
        try:
            value = float(row.get("flow"))
        except (TypeError, ValueError):
            continue
        if row_date and value == value:
            valid.append((row_date, value))
    if not valid:
        return None, None
    if highest:
        selected = max(valid, key=lambda item: (item[1], -item[0].toordinal()))
    else:
        selected = min(valid, key=lambda item: (item[1], item[0].toordinal()))
    return selected[1], selected[0]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _as_date(value: object) -> Optional[date]:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None

