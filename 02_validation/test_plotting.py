from matplotlib.figure import Figure

from app import prepare_plot_data


def test_sample_daily_response_plots_non_empty_series():
    rows = [
        {"date": "2026-01-01T00:00:00Z", "flow": "12.5"},
        {"date": "2026-01-02T00:00:00Z", "flow": "13.0"},
        {"date": "2026-01-03T00:00:00Z", "flow": "not available"},
    ]

    dates, flows = prepare_plot_data(rows)
    axes = Figure().add_subplot(111)
    axes.plot(dates, flows)

    assert len(rows) == 3
    assert len(axes.lines[0].get_xdata()) == 2
    assert len(axes.lines[0].get_ydata()) == 2
