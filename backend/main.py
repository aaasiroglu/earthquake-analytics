"""USGS ve AFAD depremlerini tek biçimde sunan API."""
import logging
from datetime import datetime, timedelta, timezone
from typing import Literal

import pandas as pd
import requests
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
AFAD_URL = "https://deprem.afad.gov.tr/apiv2/event/filter"
TIMEOUT = 15

log = logging.getLogger("earthquakes")
app = FastAPI(title="Earthquake Analytics API")

# CORS (frontend'e erişim için)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Failed-Sources"],
)


def parse_period(start: str | None, end: str | None) -> tuple[datetime, datetime]:
    """Varsayılan son 30 gün. Saatsiz bitiş tarihi o günün tamamını kapsar."""
    try:
        last = datetime.fromisoformat(end) if end else datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
        if end and len(end) == 10:
            last += timedelta(days=1, seconds=-1)
        first = datetime.fromisoformat(start) if start else last - timedelta(days=30)
    except ValueError:
        raise HTTPException(422, "Tarihler YYYY-AA-GG ya da YYYY-AA-GGTss:dd:ss biçiminde olmalı.")
    if first.tzinfo or last.tzinfo:
        raise HTTPException(422, "Tarihleri saat dilimi eki olmadan verin.")
    if first >= last:
        raise HTTPException(422, "Başlangıç bitişten önce olmalı.")
    return first, last


def fetch_usgs(start: datetime, end: datetime, minmag: float = 0) -> list[dict]:
    r = requests.get(USGS_URL, timeout=TIMEOUT, params={
        "format": "geojson", "starttime": start.isoformat(), "endtime": end.isoformat(), "minmagnitude": minmag})
    r.raise_for_status()
    data = []
    for f in r.json()["features"]:
        lon, lat, depth = f["geometry"]["coordinates"]
        p = f["properties"]
        data.append({"lat": lat, "lon": lon, "depth": depth, "mag": p["mag"], "place": p["place"],
                     "time": pd.to_datetime(p["time"], unit="ms"), "source": "USGS"})
    return data


def fetch_afad(start: datetime, end: datetime, minmag: float = 0) -> list[dict]:
    r = requests.get(AFAD_URL, timeout=TIMEOUT, params={
        "start": start.isoformat(), "end": end.isoformat(), "orderby": "timedesc"})
    r.raise_for_status()
    body = r.json()
    # (yanıt doğrudan liste ya da {"data": [...]} olabilir)
    events = body.get("data") if isinstance(body, dict) else body
    if not isinstance(events, list):
        raise ValueError("AFAD yanıtı beklenen biçimde değil")
    data, skipped = [], 0
    for f in events:
        try:
            event = {"lat": float(f["latitude"]), "lon": float(f["longitude"]), "depth": float(f["depth"]),
                     "mag": float(f["magnitude"]), "place": f["location"], "time": pd.to_datetime(f["date"]), "source": "AFAD"}
        except (KeyError, TypeError, ValueError):
            skipped += 1
            continue
        if event["mag"] >= minmag:
            data.append(event)
    if skipped:
        log.warning("AFAD: %d kayıt okunamadı", skipped)
    if events and skipped == len(events):
        raise ValueError("AFAD kayıtlarının hiçbiri okunamadı; alan adları değişmiş olabilir")
    return data


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/earthquakes")
def get_earthquakes(
    response: Response,
    source: Literal["all", "usgs", "afad"] = "all",
    start: str | None = None,
    end: str | None = None,
    minmag: float = Query(0, ge=-2, le=10),
):
    """
    Seçilen kaynaklardaki depremler. Bir kaynak yanıt vermezse adı X-Failed-Sources
    başlığında döner; hiçbiri vermezse 502.
    """
    first, last = parse_period(start, end)
    wanted = {"usgs": fetch_usgs, "afad": fetch_afad}
    if source != "all":
        wanted = {source: wanted[source]}
    result, failed = [], []
    for name, fetch in wanted.items():
        try:
            result += fetch(first, last, minmag)
        except (requests.RequestException, KeyError, TypeError, ValueError) as error:
            log.error("%s okunamadı: %s", name, error)
            failed.append(name)
    if len(failed) == len(wanted):
        raise HTTPException(502, f"Kaynaklara ulaşılamadı: {', '.join(failed)}")
    if failed:
        response.headers["X-Failed-Sources"] = ",".join(failed)
    return result
