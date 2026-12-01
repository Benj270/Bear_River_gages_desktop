from pathlib import Path

import pandas as pd

from bear_river.result_export import export_results


SITE = {"site_no": "10125900", "name": "Test gage", "drainage_area": 709.0, "flow": 47.2, "time": "2026-11-29T18:30:00Z"}
ROWS = [{"date": "2026-01-01", "flow": 10.0}, {"date": "2026-01-02", "flow": 20.0}]
RECORD_ROWS = ROWS + [{"date": "2020-06-01", "flow": 100.0}, {"date": "2020-06-02", "flow": 1.0}]


def test_csv_export_contains_daily_and_summary(tmp_path: Path):
    destination = tmp_path / "results.csv"
    export_results(destination, site=SITE, daily_rows=ROWS, continuous_mean=15.0, continuous_count=2)
    text = destination.read_text(encoding="utf-8")
    assert "Daily flow (cfs)" in text
    assert "Summary" in text
    assert "Drainage area (mi²)" in text


def test_excel_export_has_two_sheets(tmp_path: Path):
    destination = tmp_path / "results.xlsx"
    export_results(destination, site=SITE, daily_rows=ROWS, continuous_mean=15.0, continuous_count=2)
    workbook = pd.ExcelFile(destination)
    assert workbook.sheet_names == ["Daily flows", "Summary"]
    assert pd.read_excel(destination, sheet_name="Summary").iloc[0, 1] == "10125900"


def test_export_uses_full_record_for_record_extrema(tmp_path: Path):
    destination = tmp_path / "results.xlsx"
    export_results(destination, site=SITE, daily_rows=ROWS, record_rows=RECORD_ROWS)
    summary = pd.read_excel(destination, sheet_name="Summary").set_index("Metric")["Value"]
    assert summary["Annual high (cfs)"] == 20
    assert summary["Record high (cfs)"] == 100
    assert summary["Annual low (cfs)"] == 10
    assert summary["Record low (cfs)"] == 1

