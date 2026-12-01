from datetime import datetime, timezone, date

from bear_river.calcs import classify_flow, extrema, is_recent, range_mean, recency_age_days


def test_recency_and_rounding_inputs():
    age = recency_age_days(datetime(2026, 1, 15, 12, tzinfo=timezone.utc), datetime(2026, 1, 10, 12, tzinfo=timezone.utc))
    assert age == 5
    assert is_recent(age)
    assert f"{1234.56:.1f}" == "1234.6"
    assert f"{345.678:.1f}" == "345.7"


def test_range_mean_ignores_missing():
    mean, count = range_mean([100, 125, 150, None])
    assert mean == 125
    assert count == 3


def test_range_mean_scales_linearly():
    mean, count = range_mean([100 * 2, 125 * 2, 150 * 2, None])
    assert mean == 250
    assert count == 3


def test_range_mean_ignores_non_finite_values():
    mean, count = range_mean([1, float("nan"), float("inf"), 3])
    assert mean == 2
    assert count == 2


def test_category_boundaries():
    assert classify_flow(75, 100) == "normal"
    assert classify_flow(125, 100) == "normal"
    assert classify_flow(74, 100) == "well below normal"
    assert classify_flow(126, 100) == "well above normal"


def test_extrema_ties_use_earliest_date():
    rows = [{"date": "2024-01-02", "flow": 10}, {"date": "2024-01-01", "flow": 10}, {"date": "2024-01-03", "flow": 2}]
    assert extrema(rows, True) == (10.0, date(2024, 1, 1))
    assert extrema(rows, False) == (2.0, date(2024, 1, 3))

