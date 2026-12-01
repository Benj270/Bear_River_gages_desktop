"""Tkinter desktop viewer for Bear River USGS gages."""

from __future__ import annotations

import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.dates import DateFormatter
from matplotlib.figure import Figure
import pandas as pd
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
        self.record_rows: list[dict] = []
        self.continuous_rows: list[dict] = []
        self.displayed_year: int | None = None
        self.comparison_site: dict | None = None
        self.comparison_rows: list[dict] = []
        self.comparison_relationship = "unavailable"
        self.api_mean_flow: float | None = None
        self.api_valid_count = 0
        self.replay_result: dict[str, object] = {}
        self.replay_date = date.today()
        self.playing = False
        self.map_markers: list[object] = []
        self.map_boundary: list[list[tuple[float, float]]] = []
        self.upstream_site_ids: set[str] = set()
        self.gage_histories: dict[str, list[dict]] = {}
        self.marker_histories_requested = False
        self.marker_icons: dict[tuple[str, str, str], tk.PhotoImage] = {}
        self._build_ui()
        self._load_gages()

    def _build_ui(self) -> None:
        self.status = tk.StringVar(value="Loading recent gages…")
        self.site_var = tk.StringVar(value="Select a gage")
        self.details = tk.StringVar(value="No gage selected")
        self.replay_var = tk.StringVar(value=self.replay_date.isoformat())
        self.year_var = tk.StringVar(value=str(self.replay_date.year))
        self.range_mean_details = tk.StringVar(value="Mean of 15-minute readings: No data available")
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

        scroll_container = ttk.Frame(self)
        scroll_container.pack(fill="both", expand=True)
        scroll_canvas = tk.Canvas(scroll_container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(scroll_container, orient="vertical", command=scroll_canvas.yview)
        scrollbar.pack(side="right", fill="y")
        scroll_canvas.pack(side="left", fill="both", expand=True)
        scroll_canvas.configure(yscrollcommand=scrollbar.set)
        root = ttk.Frame(scroll_canvas, padding=10)
        root_window = scroll_canvas.create_window((0, 0), window=root, anchor="nw")
        root.bind("<Configure>", lambda _event: scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all")))
        scroll_canvas.bind("<Configure>", lambda event: scroll_canvas.itemconfigure(root_window, width=event.width))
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
        ttk.Checkbutton(controls, text="Include historical gages", variable=self.historical, command=self._toggle_historical).pack(side="left")
        ttk.Button(controls, text="−", width=3, command=lambda: self._change_zoom(-1)).pack(side="right")
        ttk.Button(controls, text="+", width=3, command=lambda: self._change_zoom(1)).pack(side="right", padx=(2, 0))
        ttk.Label(controls, text="Zoom").pack(side="right", padx=(8, 2))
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
        ttk.Label(left, textvariable=self.range_mean_details, anchor="w").pack(fill="x", pady=(2, 0))
        ttk.Label(left, text="● recent   ◆ historical   blue below normal   green normal   orange above normal   gray unavailable", anchor="w", wraplength=760).pack(fill="x")

        right = ttk.Frame(panes, padding=6)
        panes.add(right, weight=2)
        ttk.Label(right, text="Gages", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        self.gage_list = tk.Listbox(right, height=12, exportselection=False)
        self.gage_list.pack(fill="x", pady=4)
        self.gage_list.bind("<<ListboxSelect>>", self._select_gage)
        ttk.Label(right, textvariable=self.details, justify="left", wraplength=360).pack(anchor="w", pady=10)
        self.open_usgs_button = ttk.Button(right, text="Open USGS page", command=self._open_usgs, state="disabled")
        self.open_usgs_button.pack(anchor="w")
        compare_controls = ttk.Frame(right)
        compare_controls.pack(fill="x", pady=(4, 0))
        ttk.Button(compare_controls, text="Compare gage", command=self._compare_gage).pack(side="left")
        ttk.Button(compare_controls, text="Exit comparison", command=self._clear_comparison).pack(side="left", padx=4)
        self.relationship_label = ttk.Label(right, text="Comparison: off", wraplength=360)
        self.relationship_label.pack(anchor="w", pady=(4, 0))
        ttk.Separator(right).pack(fill="x", pady=10)
        ttk.Label(right, text="Replay", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        replay = ttk.Frame(right)
        replay.pack(fill="x")
        ttk.Button(replay, text="<", command=lambda: self._step_replay(-1)).pack(side="left")
        self.play_button = ttk.Button(replay, text="Play", command=self._toggle_play)
        self.play_button.pack(side="left", padx=4)
        ttk.Button(replay, text=">", command=lambda: self._step_replay(1)).pack(side="left")
        ttk.Button(replay, text="7d", command=lambda: self._step_replay(7)).pack(side="left", padx=(4, 0))
        ttk.Button(replay, text="30d", command=lambda: self._step_replay(30)).pack(side="left", padx=(2, 0))
        ttk.Label(replay, text="Year").pack(side="left", padx=(8, 2))
        ttk.Entry(replay, textvariable=self.year_var, width=6).pack(side="left")
        ttk.Button(replay, text="Load year", command=self._update_year).pack(side="left", padx=4)
        ttk.Entry(replay, textvariable=self.replay_var, width=12).pack(side="left")
        ttk.Button(replay, text="Update", command=self._update_replay).pack(side="left", padx=4)
        self.replay_slider = ttk.Scale(right, from_=0, to=1, command=self._slider_replay)
        self.replay_slider.pack(fill="x", pady=4)
        ttk.Label(right, text="Replay date; use the slider or step/play controls.", wraplength=360).pack(anchor="w", pady=4)
        ttk.Label(right, text="Upstream gages", font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(6, 2))
        self.upstream_table = ttk.Treeview(right, columns=("site", "name", "area", "share", "incremental"), show="headings", height=6)
        for column, heading, width in (("site", "Site", 75), ("name", "Name", 150), ("area", "Area mi²", 70), ("share", "Share %", 60), ("incremental", "Increment mi²", 85)):
            self.upstream_table.heading(column, text=heading)
            self.upstream_table.column(column, width=width, anchor="w")
        self.upstream_table.pack(fill="x", pady=2)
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
        try:
            boundary = self.client.huc_boundary()
        except Exception:
            boundary = []
        self.after(0, lambda: self._set_gages(gages, boundary))

    def _set_gages(self, gages: list[dict], boundary: list[list[tuple[float, float]]]) -> None:
        self.gages = gages
        self.map_boundary = boundary
        self._render_gages()
        self._render_map()
        self.status.set(f"{sum(is_recent(g.get('age_days')) for g in gages)} recent gages found")

    def _toggle_historical(self) -> None:
        self._render_gages()
        self._render_map()

    def _load_marker_histories(self, gages: list[dict]) -> None:
        def load(gage: dict) -> tuple[str, list[dict]]:
            rows = self.client.daily(gage["site_no"], date(1900, 1, 1), date.today())
            return gage["site_no"], rows

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(load, gage) for gage in gages]
            for future in as_completed(futures):
                try:
                    site_no, rows = future.result()
                except Exception:
                    continue
                self.after(0, lambda site_no=site_no, rows=rows: self._set_marker_history(site_no, rows))

    def _set_marker_history(self, site_no: str, rows: list[dict]) -> None:
        self.gage_histories[site_no] = rows
        gage = next((item for item in self.gages if item.get("site_no") == site_no), None)
        if gage is not None:
            flow = next((row.get("flow") for row in rows if str(row.get("date", ""))[:10] == self.replay_date.isoformat()), None)
            try:
                current_flow = float(flow) if flow is not None else None
            except (TypeError, ValueError):
                current_flow = None
            gage["category"] = classify_flow(current_flow, median_for_date(rows, self.replay_date))
            self._render_map()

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
        self.map_area.delete_all_polygon()
        self.map_markers = []
        for ring in self.map_boundary:
            self.map_area.set_polygon(ring, outline_color="#1F4E79", fill_color=None, border_width=2)
        if self.map_boundary:
            self.after_idle(self._fit_map_to_boundary)
        for gage in self.gages:
            if not self.historical.get() and not is_recent(gage.get("age_days")):
                continue
            if gage.get("latitude") is None or gage.get("longitude") is None:
                continue
            color = self._flow_category_color(gage)
            shape = "circle" if is_recent(gage.get("age_days")) else "diamond"
            outline = "#000000" if gage.get("site_no") in self.upstream_site_ids or gage is self.selected else None
            if self.comparison_site and gage.get("site_no") == self.comparison_site.get("site_no"):
                outline = "#8B5A2B"
            marker = self.map_area.set_marker(gage["latitude"], gage["longitude"], text=None, icon=self._marker_icon(shape, color, outline), command=self._map_marker_selected, data=gage)
            self.map_markers.append(marker)

    def _map_marker_selected(self, marker: object) -> None:
        gage_data = getattr(marker, "data", None)
        site_no = str(gage_data.get("site_no", "")) if isinstance(gage_data, dict) else ""
        visible = [g for g in self.gages if self.historical.get() or is_recent(g.get("age_days"))]
        for gage in visible:
            if gage.get("site_no") == site_no:
                self.gage_list.selection_clear(0, tk.END)
                self.gage_list.selection_set(visible.index(gage))
                self._select_gage(None)
                return

    def _fit_map_to_boundary(self) -> None:
        if TkinterMapView is None or not self.map_boundary:
            return
        positions = [point for ring in self.map_boundary for point in ring]
        north = max(point[0] for point in positions)
        south = min(point[0] for point in positions)
        west = min(point[1] for point in positions)
        east = max(point[1] for point in positions)
        self.map_area.fit_bounding_box((north, west), (south, east))

    def _change_zoom(self, amount: int) -> None:
        if TkinterMapView is None:
            return
        current_zoom = getattr(self, "map_zoom", 8)
        self.map_zoom = max(0, min(18, current_zoom + amount))
        self.map_area.set_zoom(self.map_zoom)

    def _select_gage(self, _event: object) -> None:
        selection = self.gage_list.curselection()
        if not selection:
            return
        visible = [g for g in self.gages if self.historical.get() or is_recent(g.get("age_days"))]
        self.selected = visible[selection[0]]
        gage = self.selected
        self.open_usgs_button.configure(state="normal")
        self.upstream_site_ids = set()
        self.comparison_site = None
        self.comparison_rows = []
        self.relationship_label.configure(text="Comparison: off")
        reading_time = parse_time(gage.get("time"))
        self.details.set(f"{gage['name']}\nUSGS {gage['site_no']}\nDrainage area: {gage.get('drainage_area') or 'Unavailable'} mi²\nLatest flow: {gage.get('flow') or 'Unavailable'} cfs\nReading: {reading_time or 'Unavailable'}\nApproval: {gage.get('approval') or 'Unavailable'}")
        area = gage.get("drainage_area")
        area_text = f"{float(area):.1f} mi²" if area is not None else "unavailable"
        flow = gage.get("flow")
        flow_text = f"{float(flow):.1f} cfs" if flow is not None else "Unavailable"
        reading_text = format_local_time(reading_time, gage.get("timezone")) if reading_time else "Unavailable"
        self.details.set(f"{gage['name']}\nUSGS {gage['site_no']}\nDrainage area: {area_text}\nLatest flow: {flow_text}\nReading: {reading_text}\nApproval: {gage.get('approval') or 'Unavailable'}")
        threading.Thread(target=self._fetch_site_data, args=(gage["site_no"],), daemon=True).start()
        threading.Thread(target=self._fetch_relations, args=(gage["site_no"],), daemon=True).start()

    def _fetch_site_data(self, site_no: str) -> None:
        end = date.today()
        start = end - timedelta(days=365)
        try:
            rows = self.client.daily(site_no, start, end)
        except Exception as exc:
            self.after(0, lambda error=exc: self.status.set(f"No daily flow data available: {error}"))
            return
        try:
            record_rows = self.client.daily(site_no, date(1900, 1, 1), end)
        except Exception:
            record_rows = rows
        try:
            continuous = self.client.continuous(site_no, start, end)
        except Exception:
            continuous = []
        self.after(0, lambda: self._set_site_data(site_no, rows, record_rows, continuous))

    def _set_site_data(self, site_no: str, rows: list[dict], record_rows: list[dict] | None = None, continuous_rows: list[dict] | None = None) -> None:
        if not self.selected or self.selected.get("site_no") != site_no:
            return
        self.continuous_rows = continuous_rows or []
        self.api_mean_flow, self.api_valid_count = range_mean(row.get("flow") for row in self.continuous_rows)
        self.daily_rows = rows
        self.record_rows = record_rows or rows
        self.file_menu.entryconfigure("Export results…", state="normal")
        available_years = [str(row.get("date", ""))[:4] for row in self.record_rows if str(row.get("date", ""))[:4].isdigit()]
        self.displayed_year = max((int(year) for year in available_years), default=date.today().year)
        self.year_var.set(str(self.displayed_year))
        self._set_year_rows(reset_replay=True)
        if self.selected:
            replay_flow = self.replay_result.get("flow")
            self.selected["category"] = classify_flow(replay_flow if isinstance(replay_flow, (int, float)) else None, median_for_date(self.record_rows, self.replay_date))
            self._render_map()
        self._plot_hydrograph()
        high, high_date = extrema(self.daily_rows, True)
        low, low_date = extrema(self.daily_rows, False)
        record_high, record_high_date = extrema(self.record_rows, True)
        record_low, record_low_date = extrema(self.record_rows, False)
        self._update_range_mean_label()
        self.status.set(f"Daily data loaded: {len(self.daily_rows)} days; {self.api_valid_count} valid 15-minute readings" if self.daily_rows else "No daily flow data available")
        if self.selected:
            self.details.set(self.details.get() + f"\nAnnual high: {high:.1f} cfs ({high_date})" if high is not None else "")
            self.details.set(self.details.get() + f"\nAnnual low: {low:.1f} cfs ({low_date})" if low is not None else "")
            self.details.set(self.details.get() + f"\nRecord high: {record_high:.1f} cfs ({record_high_date})" if record_high is not None else "")
            self.details.set(self.details.get() + f"\nRecord low: {record_low:.1f} cfs ({record_low_date})" if record_low is not None else "")

    def _set_year_rows(self, *, reset_replay: bool) -> None:
        if self.displayed_year is None:
            return
        selected_rows = [row for row in self.record_rows if str(row.get("date", ""))[:4] == str(self.displayed_year)]
        if selected_rows:
            self.daily_rows = selected_rows
        if reset_replay:
            self.replay_slider.configure(to=max(1, len(self.daily_rows) - 1))
            self._set_replay_to_latest(self.daily_rows)

    def _update_year(self) -> None:
        try:
            year = int(self.year_var.get())
        except ValueError:
            messagebox.showerror("Replay year", "Enter a four-digit year.")
            return
        if not any(str(row.get("date", ""))[:4] == str(year) for row in self.record_rows):
            messagebox.showerror("Replay year", "No daily data is available for that year.")
            return
        self.displayed_year = year
        self._set_year_rows(reset_replay=True)
        self._plot_hydrograph()
        self._update_replay()
        if self.selected:
            threading.Thread(target=self._fetch_year_continuous, args=(self.selected["site_no"], year), daemon=True).start()

    def _fetch_year_continuous(self, site_no: str, year: int) -> None:
        start = date(year, 1, 1)
        end = min(date(year, 12, 31), date.today())
        try:
            rows = self.client.continuous(site_no, start, end)
        except Exception:
            rows = []
        self.after(0, lambda: self._set_year_continuous(site_no, rows))

    def _set_year_continuous(self, site_no: str, rows: list[dict]) -> None:
        if not self.selected or self.selected.get("site_no") != site_no:
            return
        self.continuous_rows = rows
        self.api_mean_flow, self.api_valid_count = range_mean(row.get("flow") for row in rows)
        self._update_range_mean_label()

    def _update_range_mean_label(self) -> None:
        if self.api_mean_flow is None or not self.continuous_rows:
            self.range_mean_details.set("Mean of 15-minute readings: No data available")
            return
        times = pd.to_datetime(pd.Series([row.get("time") for row in self.continuous_rows]), errors="coerce", utc=True).dropna()
        date_range = f"{times.min().date()} through {times.max().date()}" if not times.empty else "date range unavailable"
        self.range_mean_details.set(f"Mean of 15-minute readings: {self.api_mean_flow:.4f} cfs ({date_range}; {self.api_valid_count} valid readings)")

    def _fetch_relations(self, site_no: str) -> None:
        try:
            upstream_ids = self.client.upstream(site_no)
        except Exception:
            upstream_ids = []
        self.after(0, lambda: self._set_upstream(site_no, upstream_ids))

    def _set_upstream(self, site_no: str, site_ids: list[str]) -> None:
        self.upstream_table.delete(*self.upstream_table.get_children())
        if not self.selected or self.selected.get("site_no") != site_no:
            return
        selected_area = float(self.selected.get("drainage_area") or 0)
        loaded = {gage.get("site_no"): gage for gage in self.gages}
        self.upstream_site_ids = set(site_ids)
        previous_area = 0.0
        unique_ids = sorted(set(site_ids), key=lambda site_id: float(loaded.get(site_id, {}).get("drainage_area") or 0))
        for site_no in unique_ids:
            gage = loaded.get(site_no)
            if not gage:
                continue
            area = float(gage.get("drainage_area") or 0)
            share = area / selected_area * 100 if selected_area else None
            incremental = max(0.0, area - previous_area) if previous_area else None
            self.upstream_table.insert("", "end", values=(site_no, gage.get("name", ""), f"{area:.1f}", f"{share:.1f}" if share is not None else "", f"{incremental:.1f}" if incremental is not None else ""))
            previous_area = area
        self._render_map()

    def _compare_gage(self) -> None:
        if not self.selected:
            return
        site_no = simpledialog.askstring("Compare gage", "Enter the second USGS site number:")
        if not site_no or site_no == self.selected.get("site_no"):
            return
        comparison = next((gage for gage in self.gages if gage.get("site_no") == site_no.strip()), None)
        if comparison is None:
            messagebox.showerror("Compare gage", "That site is not in the loaded Bear River gage list.")
            return
        self.comparison_site = comparison
        threading.Thread(target=self._fetch_comparison, args=(self.selected["site_no"], site_no.strip()), daemon=True).start()

    def _fetch_comparison(self, primary_site_no: str, site_no: str) -> None:
        try:
            rows = self.client.daily(site_no, date.today() - timedelta(days=365), date.today())
            relationship = self.client.relationship(primary_site_no, site_no)
        except Exception as exc:
            self.after(0, lambda error=exc: messagebox.showerror("Compare gage", str(error)))
            return
        self.after(0, lambda: self._set_comparison(primary_site_no, site_no, rows, relationship))

    def _set_comparison(self, primary_site_no: str, site_no: str, rows: list[dict], relationship: str) -> None:
        if not self.selected or self.selected.get("site_no") != primary_site_no:
            return
        if not self.comparison_site or self.comparison_site.get("site_no") != site_no:
            return
        self.comparison_rows = rows
        self.comparison_relationship = relationship
        peak, peak_date = extrema(rows, True)
        primary_peak, primary_peak_date = extrema(self.daily_rows, True)
        peak_text = f"; comparison peak {peak:.1f} cfs on {peak_date}" if peak is not None else "; comparison peak unavailable"
        primary_text = f"; primary peak {primary_peak:.1f} cfs on {primary_peak_date}" if primary_peak is not None else "; primary peak unavailable"
        self.relationship_label.configure(text=f"Comparison: {relationship}{primary_text}{peak_text}")
        self._render_map()
        self._plot_hydrograph()

    def _clear_comparison(self) -> None:
        self.comparison_site = None
        self.comparison_rows = []
        self.relationship_label.configure(text="Comparison: off")
        self._render_map()
        self._plot_hydrograph()

    def _plot_hydrograph(self) -> None:
        self.chart_axes.clear()
        self._plot_rows(self.daily_rows, color="#2F80ED", label=self.selected.get("site_no", "Selected") if self.selected else "Selected")
        if self.comparison_rows and self.comparison_site:
            self._plot_rows(self.comparison_rows, color="#8B5A2B", label=self.comparison_site.get("site_no", "Comparison"))
        self.chart_axes.set_title("Daily discharge hydrograph")
        self.chart_axes.set_xlabel("Date")
        self.chart_axes.set_ylabel("Flow (cfs)")
        self.chart_axes.xaxis.set_major_formatter(DateFormatter("%Y-%m-%d"))
        self.chart_axes.grid(True, alpha=0.25)
        self.chart_axes.legend(loc="best")
        self.figure.autofmt_xdate()
        self.chart_canvas.draw_idle()

    def _plot_rows(self, rows: list[dict], *, color: str, label: str) -> None:
        dates, flows = prepare_plot_data(rows)
        print(f"Hydrograph rows fetched: {len(rows)}; non-NaN rows after conversion: {len(dates)}")
        self.chart_axes.plot(dates, flows, color=color, linewidth=1.2, label=label)

    def _set_replay_to_latest(self, rows: list[dict]) -> None:
        dates = pd.to_datetime(pd.Series([row.get("date") for row in rows]), errors="coerce")
        flows = pd.to_numeric(pd.Series([row.get("flow") for row in rows]), errors="coerce")
        valid = dates.notna() & flows.notna()
        if not valid.any():
            return
        latest_index = dates[valid].idxmax()
        self.replay_date = dates.iloc[latest_index].date()
        self.replay_var.set(self.replay_date.isoformat())
        self.replay_slider.set(latest_index)
        self.replay_result = {"date": self.replay_date, "flow": float(flows.iloc[latest_index])}

    def _marker_icon(self, shape: str, color: str, outline: str | None = None) -> tk.PhotoImage:
        key = (shape, color, outline or "")
        if key in self.marker_icons:
            return self.marker_icons[key]
        icon = tk.PhotoImage(width=15, height=15)
        for y in range(15):
            for x in range(15):
                distance = abs(x - 7) + abs(y - 7) if shape == "diamond" else ((x - 7) ** 2 + (y - 7) ** 2) ** 0.5
                radius = 7 if shape == "diamond" else 6
                if distance <= radius:
                    icon.put(outline if outline and distance >= radius - 1 else color, (x, y))
        self.marker_icons[key] = icon
        return icon

    @staticmethod
    def _flow_category_color(gage: dict) -> str:
        category = gage.get("category", gage.get("flow_category", "no data"))
        return {"well below normal": "#2F80ED", "normal": "#2E7D32", "well above normal": "#D97706", "no data": "#8A8A8A"}.get(category, "#8A8A8A")

    def _update_replay(self) -> None:
        try:
            target = date.fromisoformat(self.replay_var.get())
        except ValueError:
            messagebox.showerror("Replay date", "Enter a date as YYYY-MM-DD.")
            return
        flow = next((float(row["flow"]) for row in self.daily_rows if str(row.get("date"))[:10] == target.isoformat()), None)
        median_flow = median_for_date(self.record_rows, target)
        category = classify_flow(flow, median_flow)
        self.replay_result = {"date": target, "flow": flow, "median": median_flow, "category": category}
        if not self.marker_histories_requested:
            self.marker_histories_requested = True
            threading.Thread(target=self._load_marker_histories, args=(self.gages,), daemon=True).start()
        if self.selected:
            self.selected["category"] = category
        for gage in self.gages:
            history = self.gage_histories.get(gage.get("site_no", ""))
            if history:
                try:
                    target_flow = next((row.get("flow") for row in history if str(row.get("date", ""))[:10] == target.isoformat()), None)
                    current_flow = float(target_flow) if target_flow is not None else None
                except (TypeError, ValueError):
                    current_flow = None
                gage["category"] = classify_flow(current_flow, median_for_date(history, target))
        self._render_map()
        self._mark_replay_date(target)
        self.status.set(f"Replay {target}: {flow if flow is not None else 'no data'} cfs; median {median_flow if median_flow is not None else 'no data'}; {category}")

    def _mark_replay_date(self, target: date) -> None:
        self._plot_hydrograph()
        self.chart_axes.axvline(datetime.combine(target, datetime.min.time()), color="#D97706", linestyle="--", label="Replay date")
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
        self.play_button.configure(text="Pause" if self.playing else "Play")
        if self.playing:
            self._play_step()

    def _play_step(self) -> None:
        if not self.playing or not self.daily_rows:
            return
        current = int(float(self.replay_slider.get()))
        if current >= len(self.daily_rows) - 1:
            self.playing = False
            self.play_button.configure(text="Play")
            return
        self._step_replay(7)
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
            export_results(path, site=self.selected, daily_rows=self.daily_rows, record_rows=self.record_rows, continuous_mean=self.api_mean_flow, continuous_count=self.api_valid_count, replay_date=self.replay_result.get("date"), replay_flow=self.replay_result.get("flow"), replay_median=self.replay_result.get("median"), replay_category=self.replay_result.get("category"))
        except (ExportError, OSError, ValueError) as exc:
            messagebox.showerror("Export results", str(exc))
            return
        self.status.set(f"Exported results to {path}")


def prepare_plot_data(rows: list[dict]) -> tuple[list[pd.Timestamp], list[float]]:
    dates = pd.to_datetime(pd.Series([row.get("date") for row in rows]), errors="coerce")
    flows = pd.to_numeric(pd.Series([row.get("flow") for row in rows]), errors="coerce")
    valid = dates.notna() & flows.notna()
    return dates[valid].tolist(), flows[valid].astype(float).tolist()


def format_local_time(value: datetime, timezone_name: str | None = None) -> str:
    aware = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    try:
        zone = ZoneInfo(timezone_name or "America/Denver")
    except (KeyError, ValueError):
        zone = ZoneInfo("America/Denver")
    return aware.astimezone(zone).strftime("%Y-%m-%d %H:%M %Z")


if __name__ == "__main__":
    BearRiverApp().mainloop()

