from pathlib import Path

import pytest

from bear_river.csv_import import summarize_usgs_csv


CSV_PATH = Path(__file__).parents[1] / "01_data" / "USGS-10125900-primary-time-series.csv"


def test_usgs_export_summary_matches_supplied_file():
    summary = summarize_usgs_csv(CSV_PATH)
    assert summary.site_no == "10125900"
    assert summary.reading_count == 34792
    assert summary.valid_sample_count == 34792
    assert summary.provisional_count == 34792
    assert summary.estimated_count == 22
    assert summary.mean_flow == pytest.approx(30.4319691308)

