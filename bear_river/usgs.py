"""USGS Water Data OGC API and NLDI access."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import math
from typing import Any, Iterator

import requests


OGC_ROOT = "https://api.waterdata.usgs.gov/ogcapi/v1"
NLDI_ROOT = "https://api.water.usgs.gov/nldi"
WBD_HUC4_QUERY = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer/2/query"


class UsgsClient:
    def __init__(self, session: requests.Session | None = None, timeout: int = 20) -> None:
        self.session = session or requests.Session()
        self.timeout = timeout

    def _get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self.session.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def _items(self, collection: str, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
        url = f"{OGC_ROOT}/collections/{collection}/items"
        while url:
            payload = self._get_json(url, params if "?" not in url else None)
            yield from payload.get("features", payload.get("items", []))
            url = next((link.get("href") for link in payload.get("links", []) if link.get("rel") == "next"), None)
            params = None

    def gages(self) -> list[dict[str, Any]]:
        params = {"hydrologic_unit_code": "1601", "site_type_code": "ST", "agency_code": "USGS", "limit": 1000}
        return [self._normalize_gage(item) for item in self._items("monitoring-locations", params)]

    def huc_boundary(self) -> list[list[tuple[float, float]]]:
        payload = self._get_json(WBD_HUC4_QUERY, {"where": "huc4='1601'", "outFields": "huc4", "returnGeometry": "true", "outSR": "4326", "f": "json"})
        rings: list[list[tuple[float, float]]] = []
        for feature in payload.get("features", []):
            for ring in feature.get("geometry", {}).get("rings", []):
                rings.append([(float(point[1]), float(point[0])) for point in ring])
        return rings

    def latest_flows(self) -> dict[str, dict[str, Any]]:
        params = {"parameter_code": "00060", "statistic_id": "00011", "limit": 1000}
        result = {}
        for item in self._items("latest-continuous", params):
            props = item.get("properties", item)
            site = str(props.get("monitoring_location_id", "")).replace("USGS-", "")
            if site:
                result[site] = {"flow": props.get("value"), "time": props.get("time"), "approval": props.get("approval_status")}
        return result

    def daily(self, site_no: str, start: date, end: date) -> list[dict[str, Any]]:
        params = {"monitoring_location_id": f"USGS-{site_no}", "parameter_code": "00060", "statistic_id": "00003", "datetime": f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z", "limit": 1000}
        rows = []
        for item in self._items("daily", params):
            props = item.get("properties", item)
            rows.append({"date": str(props.get("time", props.get("date", "")))[:10], "flow": props.get("value")})
        if rows:
            return rows
        continuous = self.continuous(site_no, start, end)
        grouped: dict[str, list[float]] = defaultdict(list)
        for row in continuous:
            try:
                value = float(row["flow"])
                if math.isfinite(value):
                    grouped[str(row["time"])[:10]].append(value)
            except (KeyError, TypeError, ValueError):
                continue
        return [{"date": day, "flow": sum(values) / len(values)} for day, values in sorted(grouped.items()) if values]

    def continuous(self, site_no: str, start: date, end: date) -> list[dict[str, Any]]:
        params = {"monitoring_location_id": f"USGS-{site_no}", "parameter_code": "00060", "statistic_id": "00011", "datetime": f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z", "limit": 1000}
        rows = []
        for item in self._items("continuous", params):
            props = item.get("properties", item)
            rows.append({"time": props.get("time"), "flow": props.get("value")})
        return rows

    def upstream(self, site_no: str) -> list[str]:
        sites = []
        for mode in ("UM", "UT"):
            url = f"{NLDI_ROOT}/linked-data/nwissite/USGS-{site_no}/navigation/{mode}/nwissite"
            payload = self._get_json(url, {"distance": 9999})
            for feature in payload.get("features", []):
                identifier = feature.get("properties", {}).get("identifier", "")
                if identifier.startswith("USGS-"):
                    sites.append(identifier.removeprefix("USGS-"))
        return list(dict.fromkeys(sites))

    def relationship(self, primary_site: str, comparison_site: str) -> str:
        primary_upstream = set(self.upstream(primary_site))
        comparison_upstream = set(self.upstream(comparison_site))
        if comparison_site in primary_upstream:
            return "primary is downstream of comparison"
        if primary_site in comparison_upstream:
            return "primary is upstream of comparison"
        if primary_upstream & comparison_upstream:
            return "connected but unordered"
        return "connected relationship unavailable"

    @staticmethod
    def _normalize_gage(item: dict[str, Any]) -> dict[str, Any]:
        props = item.get("properties", item)
        geometry = item.get("geometry", {})
        coordinates = geometry.get("coordinates", [None, None])
        site = str(props.get("monitoring_location_number", props.get("monitoring_location_id", props.get("site_no", item.get("id", ""))))).replace("USGS-", "")
        timezone_name = props.get("time_zone") or props.get("timezone") or props.get("time_zone_name")
        if timezone_name is None:
            timezone_name = {"MST": "America/Denver", "MDT": "America/Denver", "PST": "America/Los_Angeles", "PDT": "America/Los_Angeles", "CST": "America/Chicago", "CDT": "America/Chicago", "EST": "America/New_York", "EDT": "America/New_York"}.get(props.get("time_zone_abbreviation"))
        return {"site_no": site, "name": props.get("monitoring_location_name", props.get("name", site)), "drainage_area": props.get("drainage_area"), "latitude": coordinates[1], "longitude": coordinates[0], "timezone": timezone_name}


def parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None

