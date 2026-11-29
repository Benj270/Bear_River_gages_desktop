"""Tkinter desktop viewer for Bear River USGS gages."""

from __future__ import annotations

import threading
import webbrowser
from datetime import date, datetime, timedelta, timezone
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
try:
    from tkintermapview import TkinterMapView
except ImportError:
    TkinterMapView = None

from bear_river.calcs import classify_flow, extrema, is_recent, median_for_date, range_mean, recency_age_days
from bear_river.csv_import import CsvImportError, CsvSummary, summarize_usgs_csv
from bear_river.result_export import ExportError, export_results
from bear_river.usgs import UsgsClient, parse_time


class BearRiverApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Bear River Gage Data")
        self.geometry("1280x800")
        self.client = UsgsClient()
        self.gages: list[dict] = []
        self.latest: dict = {}
        self.selected: dict | None = None
        self.daily_rows: list[dict] = []
        self.api_mean_flow: float | None = None
        self.api_valid_count = 0
        self.replay_result: dict[str, object] = {}
        self.replay_date = date.today()
        self.playing = False
        self.map_markers: list[object] = []
        self._build_ui()
        self._load_gages()

    def _build_ui(self) -> None:
        self.status = tk.StringVar(value="Loading recent gages…")
        self.site_var = tk.StringVar(value="Select a gage")
        self.details = tk.StringVar(value="No gage selected")
        self.replay_var = tk.StringVar(value=self.replay_date.isoformat())
        self.historical = tk.BooleanVar(value=False)

        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=False)
        self.file_menu = file_menu
        file_menu.add_command(label="Open USGS CSV…", command=self._open_csv)
        file_menu.add_command(label="Export results…", command=self._export_results, state="disabled")
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menu.add_cascade(label="File", menu=file_menu)
        self.config(menu=menu)

        root = ttk.Frame(self, padding=10)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="Bear River Gage Data", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(root, text="USGS stream gages in the Bear River Basin (HUC 1601)").pack(anchor="w", pady=(0, 8))
        panes = ttk.PanedWindow(root, orient="horizontal")
        panes.pack(fill="both", expand=True)

        left = ttk.Frame(panes, padding=6)
        panes.add(left, weight=3)
        if TkinterMapView is not None:
            self.map_area = TkinterMapView(left, corner_radius=0)
            self.map_area.pack(fill="both", expand=True)
            self.map_area.set_tile_server("https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}")
            self.map_area.set_position(41.6, -111.3)
            self.map_area.set_zoom(8)
        else:
            self.map_area = tk.Canvas(left, background="#dcecf5", highlightthickness=0)
            self.map_area.pack(fill="both", expand=True)
            self.map_area.create_text(20, 20, anchor="nw", text="USGS Topo map unavailable: install tkintermapview", fill="#224b5f", font=("Segoe UI", 12))
        controls = ttk.Frame(left)
        controls.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(controls, text="Include historical gages", variable=self.historical, command=self._render_gages).pack(side="left")
        ttk.Button(controls, text="-", width=3, command=lambda: self.map_area.set_zoom(max(0, self.map_area.zoom - 1)) if TkinterMapView is not None else None).pack(side="right")
        ttk.Button(controls, text="+", width=3, command=lambda: self.map_area.set_zoom(min(18, self.map_area.zoom + 1)) if TkinterMapView is not None else None).pack(side="right", padx=(0, 4))
        ttk.Button(controls, text="−", width=3, command=lambda: None).pack(side="right")
        ttk.Button(controls, text="+", width=3, command=lambda: None).pack(side="right", padx=(0, 4))
        chart_frame = ttk.Frame(left)
        chart_frame.pack(fill="both", expand=True, pady=(8, 0))
        self.figure = Figure(figsize=(6, 3), dpi=100)
        self.chart_axes = self.figure.add_subplot(111)
        self.chart_axes.set_title("Daily discharge hydrograph")
        self.chart_axes.set_xlabel("Date")
        self.chart_axes.set_ylabel("Flow (cfs)")
        self.chart_canvas = FigureCanvasTkAgg(self.figure, master=chart_frame)
        self.chart_canvas.get_tk_widget().pack(fill="both", expand=True)
        NavigationToolbar2Tk(self.chart_canvas, chart_frame).update()

        right = ttk.Frame(panes, padding=6)
        panes.add(right, weight=2)
        ttk.Label(right, text="Gages", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        self.gage_list = tk.Listbox(right, height=12, exportselection=False)
        self.gage_list.pack(fill="x", pady=4)
        self.gage_list.bind("<<ListboxSelect>>", self._select_gage)
        ttk.Checkbutton(right, text="Include gages without recent data", variable=self.historical, command=self._render_gages).pack(anchor="w")
        ttk.Label(right, textvariable=self.details, justify="left", wraplength=360).pack(anchor="w", pady=10)
        ttk.Button(right, text="Open USGS page", command=self._open_usgs).pack(anchor="w")
        ttk.Separator(right).pack(fill="x", pady=10)
        ttk.Label(right, text="Replay", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        replay = ttk.Frame(right)
        replay.pack(fill="x")
        ttk.Button(replay, text="<", command=lambda: self._step_replay(-1)).pack(side="left")
        ttk.Button(replay, text="Play", command=self._toggle_play).pack(side="left", padx=4)
        ttk.Button(replay, text=">", command=lambda: self._step_replay(1)).pack(side="left")
        ttk.Entry(replay, textvariable=self.replay_var, width=12).pack(side="left")
        ttk.Button(replay, text="Update", command=self._update_replay).pack(side="left", padx=4)
        self.replay_slider = ttk.Scale(right, from_=0, to=1, command=self._slider_replay)
        self.replay_slider.pack(fill="x", pady=4)
        ttk.Label(right, text="Replay date; use the slider or step/play controls.", wraplength=360).pack(anchor="w", pady=4)
        ttk.Label(root, textvariable=self.status, relief="sunken", anchor="w").pack(fill="x", pady=(8, 0))

    def _load_gages(self) -> None:
        threading.Thread(target=self._fetch_gages, daemon=True).start()

    def _fetch_gages(self) -> None:
        try:
            gages = self.client.gages()
            latest = self.client.latest_flows()
        except Exception as exc:
            self.after(0, lambda error=exc: self.status.set(f"USGS data is unavailable: {error}"))
            return
        now = datetime.now(timezone.utc)
        for gage in gages:
            reading = latest.get(gage["site_no"], {})
            gage.update(reading)
            gage["age_days"] = recency_age_days(now, parse_time(reading.get("time")))
        self.after(0, lambda: self._set_gages(gages))

    def _set_gages(self, gages: list[dict]) -> None:
        self.gages = gages
        self._render_gages()
        self._render_map()
        self.status.set(f"{sum(is_recent(g.get('age_days')) for g in gages)} recent gages found")

    def _render_gages(self) -> None:
        self.gage_list.delete(0, tk.END)
        for gage in self.gages:
            if not self.historical.get() and not is_recent(gage.get("age_days")):
                continue
            flow = gage.get("flow")
            flow_text = f"{float(flow):.1f} cfs" if flow is not None else "no recent flow"
            self.gage_list.insert(tk.END, f"{gage['site_no']} — {gage['name']} ({flow_text})")

    def _render_map(self) -> None:
        if TkinterMapView is None:
            return
        self.map_area.delete_all_marker()
        self.map_markers = []
        for gage in self.gages:
            if not self.historical.get() and not is_recent(gage.get("age_days")):
                continue
            if gage.get("latitude") is None or gage.get("longitude") is None:
                continue
            marker = self.map_area.set_marker(gage["latitude"], gage["longitude"], text=gage["site_no"], command=self._map_marker_selected)
            self.map_markers.append(marker)

    def _map_marker_selected(self, marker: object) -> None:
        site_no = str(getattr(marker, "text", ""))
        visible = [g for g in self.gages if self.historical.get() or is_recent(g.get("age_days"))]
        for gage in visible:
            if gage.get("site_no") == site_no:
                self.gage_list.selection_clear(0, tk.END)
                self.gage_list.selection_set(visible.index(gage))
                self._select_gage(None)
                return

    def _select_gage(self, _event: object) -> None:
        selection = self.gage_list.curselection()
        if not selection:
            return
        visible = [g for g in self.gages if self.historical.get() or is_recent(g.get("age_days"))]
        self.selected = visible[selection[0]]
        gage = self.selected
        reading_time = parse_time(gage.get("time"))
        self.details.set(f"{gage['name']}\nUSGS {gage['site_no']}\nDrainage area: {gage.get('drainage_area') or 'Unavailable'} mi²\nLatest flow: {gage.get('flow') or 'Unavailable'} cfs\nReading: {reading_time or 'Unavailable'}\nApproval: {gage.get('approval') or 'Unavailable'}")
        threading.Thread(target=self._fetch_site_data, args=(gage["site_no"],), daemon=True).start()

    def _fetch_site_data(self, site_no: str) -> None:
        end = date.today()
        start = end - timedelta(days=365)
        try:
            rows = self.client.daily(site_no, start, end)
        except Exception as exc:
            self.after(0, lambda error=exc: self.status.set(f"No daily flow data available: {error}"))
            return
        try:
            continuous = self.client.continuous(site_no, start, end)
            self.api_mean_flow, self.api_valid_count = range_mean(row.get("flow") for row in continuous)
        except Exception:
            self.api_mean_flow = None
        self.after(0, lambda: self._set_site_data(rows))

    def _set_site_data(self, rows: list[dict]) -> None:
        self.daily_rows = rows
        self.file_menu.entryconfigure("Export results…", state="normal")
        self.replay_slider.configure(to=max(1, len(rows) - 1))
        self._plot_hydrograph()
        mean, count = range_mean(row.get("flow") for row in rows)
        high, high_date = extrema(rows, True)
        low, low_date = extrema(rows, False)
        self.status.set(f"Daily data loaded: {len(rows)} days; mean {mean:.4f} cfs from {count} valid readings" if mean is not None else "No daily flow data available")
        if self.selected:
            self.details.set(self.details.get() + f"\nAnnual high: {high:.1f} cfs ({high_date})" if high is not None else "")
            self.details.set(self.details.get() + f"\nAnnual low: {low:.1f} cfs ({low_date})" if low is not None else "")

    def _plot_hydrograph(self) -> None:
        self.chart_axes.clear()
        self.chart_axes.plot([row.get("date") for row in self.daily_rows], [row.get("flow") for row in self.daily_rows], color="#2F80ED", linewidth=1.2)
        self.chart_axes.set_title("Daily discharge hydrograph")
        self.chart_axes.set_xlabel("Date")
        self.chart_axes.set_ylabel("Flow (cfs)")
        self.chart_axes.grid(True, alpha=0.25)
        self.figure.autofmt_xdate()
        self.chart_canvas.draw_idle()

    def _update_replay(self) -> None:
        try:
            target = date.fromisoformat(self.replay_var.get())
        except ValueError:
            messagebox.showerror("Replay date", "Enter a date as YYYY-MM-DD.")
            return
        flow = next((float(row["flow"]) for row in self.daily_rows if str(row.get("date"))[:10] == target.isoformat()), None)
        median_flow = median_for_date(self.daily_rows, target)
        category = classify_flow(flow, median_flow)
        self.replay_result = {"date": target, "flow": flow, "median": median_flow, "category": category}
        self._mark_replay_date(target)
        self.status.set(f"Replay {target}: {flow if flow is not None else 'no data'} cfs; median {median_flow if median_flow is not None else 'no data'}; {category}")

    def _mark_replay_date(self, target: date) -> None:
        self._plot_hydrograph()
        self.chart_axes.axvline(target.isoformat(), color="#D97706", linestyle="--", label="Replay date")
        self.chart_canvas.draw_idle()

    def _slider_replay(self, value: str) -> None:
        if self.daily_rows:
            index = min(len(self.daily_rows) - 1, max(0, int(float(value))))
            self.replay_var.set(str(self.daily_rows[index].get("date", ""))[:10])

    def _step_replay(self, step: int) -> None:
        if not self.daily_rows:
            return
        current = int(float(self.replay_slider.get()))
        target = min(len(self.daily_rows) - 1, max(0, current + step))
        self.replay_slider.set(target)
        self._slider_replay(str(target))
        self._update_replay()

    def _toggle_play(self) -> None:
        self.playing = not self.playing
        if self.playing:
            self._play_step()

    def _play_step(self) -> None:
        if not self.playing or not self.daily_rows:
            return
        current = int(float(self.replay_slider.get()))
        if current >= len(self.daily_rows) - 1:
            self.playing = False
            return
        self._step_replay(1)
        self.after(500, self._play_step)

    def _open_usgs(self) -> None:
        if self.selected:
            webbrowser.open(f"https://waterdata.usgs.gov/nwis/inventory/?site_no={self.selected['site_no']}")

    def _open_csv(self) -> None:
        path = filedialog.askopenfilename(title="Open USGS continuous-discharge CSV", filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        cutoff_text = simpledialog.askstring("Optional cutoff", "End cutoff (YYYY-MM-DD or ISO timestamp), or leave blank:")
        try:
            cutoff = parse_time(cutoff_text) if cutoff_text else None
            summary = summarize_usgs_csv(path, cutoff)
        except (CsvImportError, OSError, ValueError) as exc:
            messagebox.showerror("USGS CSV", str(exc))
            return
        self._show_csv_summary(path, summary)

    def _show_csv_summary(self, path: str, summary: CsvSummary) -> None:
        mean_text = f"{summary.mean_flow:.4f} cfs" if summary.mean_flow is not None else "No data available"
        range_text = f"{summary.start_time} through {summary.end_time}" if summary.start_time else "No valid date range"
        comparison = ""
        if self.selected and summary.site_no == self.selected.get("site_no") and self.api_mean_flow is not None and summary.mean_flow is not None:
            comparison = f"\nAPI mean: {self.api_mean_flow:.4f} cfs\nDifference: {summary.mean_flow - self.api_mean_flow:+.4f} cfs"
        messagebox.showinfo("USGS CSV summary", f"File: {path}\nSite: {summary.site_no or 'Unavailable'}\nReadings: {summary.reading_count}\nValid readings: {summary.valid_sample_count}\nProvisional: {summary.provisional_count}\nEstimated: {summary.estimated_count}\nDate range: {range_text}\nRange mean: {mean_text}{comparison}")

    def _export_results(self) -> None:
        if not self.selected or not self.daily_rows:
            return
        path = filedialog.asksaveasfilename(title="Export gage results", defaultextension=".xlsx", filetypes=[("Excel workbook", "*.xlsx"), ("CSV file", "*.csv")])
        if not path:
            return
        try:
            export_results(path, site=self.selected, daily_rows=self.daily_rows, continuous_mean=self.api_mean_flow, continuous_count=self.api_valid_count, replay_date=self.replay_result.get("date"), replay_flow=self.replay_result.get("flow"), replay_median=self.replay_result.get("median"), replay_category=self.replay_result.get("category"))
        except (ExportError, OSError, ValueError) as exc:
            messagebox.showerror("Export results", str(exc))
            return
        self.status.set(f"Exported results to {path}")


if __name__ == "__main__":
    BearRiverApp().mainloop()

