from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import requests

from world_twin.models.state import IngestItemResult, IngestRequest, IngestResponse


@dataclass
class DataSourceMeta:
    name: str
    license: str
    citation: str
    access_date: date
    homepage: str


class BaseConnector:
    source: DataSourceMeta

    def fetch(self, request: IngestRequest, run_dir: Path) -> tuple[list[dict[str, Any]], str]:
        raise NotImplementedError


class GBIFConnector(BaseConnector):
    source = DataSourceMeta(
        name="GBIF",
        license="Record-level (CC0/CC BY/CC BY-NC)",
        citation="Global Biodiversity Information Facility",
        access_date=date.today(),
        homepage="https://www.gbif.org/",
    )

    def fetch(self, request: IngestRequest, run_dir: Path) -> tuple[list[dict[str, Any]], str]:
        params: dict[str, Any] = {
            "limit": request.limit,
            "offset": 0,
            "hasCoordinate": "true",
        }
        if request.bbox:
            min_lon, min_lat, max_lon, max_lat = request.bbox
            params["geometry"] = (
                f"POLYGON(({min_lon} {min_lat},{max_lon} {min_lat},{max_lon} {max_lat},"
                f"{min_lon} {max_lat},{min_lon} {min_lat}))"
            )

        response = requests.get(
            "https://api.gbif.org/v1/occurrence/search",
            params=params,
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        items = payload.get("results", [])
        return items, f"Fetched {len(items)} GBIF occurrence records."


class WorldCoverConnector(BaseConnector):
    source = DataSourceMeta(
        name="ESA WorldCover",
        license="CC BY 4.0",
        citation="ESA WorldCover project consortium",
        access_date=date.today(),
        homepage="https://esa-worldcover.org/",
    )

    def fetch(self, request: IngestRequest, run_dir: Path) -> tuple[list[dict[str, Any]], str]:
        if not request.bbox:
            return [], "WorldCover requires bbox; source skipped."

        params: dict[str, Any] = {
            "collections": "esa-worldcover",
            "limit": min(request.limit, 100),
            "bbox": ",".join(str(v) for v in request.bbox),
        }
        response = requests.get(
            "https://planetarycomputer.microsoft.com/api/stac/v1/search",
            params=params,
            timeout=30,
        )
        if response.status_code == 400:
            return [], "WorldCover STAC query returned 400; verify bbox/collection availability."
        response.raise_for_status()
        payload = response.json()
        features = payload.get("features", [])
        return features, f"Fetched {len(features)} WorldCover STAC items."


class ERA5Connector(BaseConnector):
    source = DataSourceMeta(
        name="ERA5",
        license="Copernicus CDS terms",
        citation="ECMWF Copernicus Climate Data Store",
        access_date=date.today(),
        homepage="https://cds.climate.copernicus.eu/",
    )

    def _build_month_day_lists(self, start: date, end: date) -> tuple[list[str], list[str], list[str]]:
        years = sorted({current.year for current in self._date_iter(start, end)})
        months = sorted({current.month for current in self._date_iter(start, end)})
        days = sorted({current.day for current in self._date_iter(start, end)})
        return [f"{y:04d}" for y in years], [f"{m:02d}" for m in months], [f"{d:02d}" for d in days]

    def _date_iter(self, start: date, end: date):
        current = start
        while current <= end:
            yield current
            current = date.fromordinal(current.toordinal() + 1)

    def _validate_dates(self, request: IngestRequest) -> tuple[date, date]:
        if not request.start_date or not request.end_date:
            raise ValueError("ERA5 requires both start_date and end_date in YYYY-MM-DD format.")
        start = date.fromisoformat(request.start_date)
        end = date.fromisoformat(request.end_date)
        if end < start:
            raise ValueError("ERA5 requires end_date >= start_date.")
        return start, end

    def fetch(self, request: IngestRequest, run_dir: Path) -> tuple[list[dict[str, Any]], str]:
        cds_url = os.getenv("CDSAPI_URL")
        cds_key = os.getenv("CDSAPI_KEY")
        if not cds_url or not cds_key:
            return [], "ERA5 skipped: set CDSAPI_URL and CDSAPI_KEY to enable authenticated fetch."
        if not request.bbox:
            return [], "ERA5 skipped: bbox is required to avoid global download."

        start, end = self._validate_dates(request)
        min_lon, min_lat, max_lon, max_lat = request.bbox
        area = [max_lat, min_lon, min_lat, max_lon]  # CDS expects N,W,S,E

        try:
            import cdsapi  # type: ignore
        except ModuleNotFoundError as exc:
            raise RuntimeError("cdsapi is not installed. Add cdsapi to dependencies.") from exc

        years, months, days = self._build_month_day_lists(start, end)
        target = run_dir / "era5.nc"
        client = cdsapi.Client(url=cds_url, key=cds_key, quiet=True)
        client.retrieve(
            "reanalysis-era5-single-levels",
            {
                "product_type": "reanalysis",
                "variable": [
                    "2m_temperature",
                    "total_precipitation",
                    "10m_u_component_of_wind",
                    "10m_v_component_of_wind",
                ],
                "year": years,
                "month": months,
                "day": days,
                "time": [f"{h:02d}:00" for h in range(24)],
                "area": area,
                "format": "netcdf",
            },
            str(target),
        )

        item = {
            "dataset": "reanalysis-era5-single-levels",
            "requested_at": datetime.now(timezone.utc).isoformat(),
            "bbox": request.bbox,
            "start_date": request.start_date,
            "end_date": request.end_date,
            "file": str(target.as_posix()),
            "file_size_bytes": target.stat().st_size if target.exists() else 0,
        }
        return [item], "Fetched ERA5 single-level data with CDS API."


class IngestManager:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or Path("data/raw")
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._connectors: dict[str, BaseConnector] = {
            "gbif": GBIFConnector(),
            "worldcover": WorldCoverConnector(),
            "era5": ERA5Connector(),
        }

    def _write_json(self, path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=True, indent=2)

    def _meta_dict(self, meta: DataSourceMeta) -> dict[str, Any]:
        m = asdict(meta)
        m["access_date"] = meta.access_date.isoformat()
        return m

    def run(self, request: IngestRequest) -> IngestResponse:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        run_dir = self.base_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        items: list[IngestItemResult] = []
        for source_key in request.sources:
            connector = self._connectors[source_key]
            try:
                records, message = connector.fetch(request, run_dir)
                if not records and "skipped" in message.lower():
                    items.append(
                        IngestItemResult(
                            source=source_key,
                            status="skipped",
                            records=0,
                            cache_file=None,
                            message=message,
                        )
                    )
                    continue

                cache_file = run_dir / f"{source_key}.json"
                self._write_json(cache_file, records)
                self._write_json(
                    run_dir / f"{source_key}.provenance.json",
                    {
                        "source": source_key,
                        "meta": self._meta_dict(connector.source),
                        "request": request.model_dump(),
                        "records": len(records),
                        "fetched_at": datetime.now(timezone.utc).isoformat(),
                    },
                )
                items.append(
                    IngestItemResult(
                        source=source_key,
                        status="ok",
                        records=len(records),
                        cache_file=str(cache_file.as_posix()),
                        message=message,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                items.append(
                    IngestItemResult(
                        source=source_key,
                        status="error",
                        records=0,
                        cache_file=None,
                        message=f"{type(exc).__name__}: {exc}",
                    )
                )

        self._write_json(
            run_dir / "manifest.json",
            {"run_id": run_id, "request": request.model_dump(), "items": [i.model_dump() for i in items]},
        )
        return IngestResponse(run_id=run_id, output_dir=str(run_dir.as_posix()), items=items)
