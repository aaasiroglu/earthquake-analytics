import sys
from pathlib import Path

import pytest
import requests
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))
import main  # noqa: E402

client = TestClient(main.app)
USGS = {"features": [{"geometry": {"coordinates": [28.9, 40.9, 7.0]},
                      "properties": {"mag": 3.4, "place": "Marmara", "time": 1767000000000}}]}
AFAD = [{"latitude": "40.8", "longitude": "28.5", "depth": "9.1", "magnitude": m, "location": "Silivri",
         "date": "2026-12-10T10:00:00"} for m in ("3.9", "1.2")]


@pytest.fixture
def web(monkeypatch):
    """Kaynakların yerine geçer; gönderilen parametreleri saklar."""
    class Web:
        usgs, afad, calls = USGS, AFAD, {}

        def get(self, url, params, timeout):
            name = "afad" if "afad" in url else "usgs"
            self.calls[name] = params
            body = getattr(self, name)
            if isinstance(body, Exception):
                raise body
            r = requests.Response()
            r.status_code, r.json = 200, lambda: body
            return r
    w = Web()
    w.calls = {}
    monkeypatch.setattr(main.requests, "get", w.get)
    return w


def test_both_sources_get_the_chosen_period(web):
    r = client.get("/earthquakes?start=2026-12-01&end=2026-12-15")
    assert {e["source"] for e in r.json()} == {"USGS", "AFAD"}
    assert (web.calls["afad"]["start"], web.calls["afad"]["end"]) == ("2026-12-01T00:00:00", "2026-12-15T23:59:59")
    assert (web.calls["usgs"]["starttime"], web.calls["usgs"]["endtime"]) == ("2026-12-01T00:00:00", "2026-12-15T23:59:59")


def test_magnitude_filter_and_numbers_for_afad(web):
    rows = client.get("/earthquakes?source=afad&minmag=3").json()
    assert [(e["mag"], e["lat"]) for e in rows] == [(3.9, 40.8)]


def test_afad_wrapped_in_data(web):
    web.afad = {"data": AFAD}
    assert len(client.get("/earthquakes?source=afad").json()) == 2


@pytest.mark.parametrize("broken", [requests.ConnectionError("kapalı"), {"mesaj": "bakım"}, [{"enlem": 40}]])
def test_a_failed_source_is_named_not_hidden(web, broken):
    web.afad = broken
    r = client.get("/earthquakes")
    assert r.status_code == 200 and r.headers["X-Failed-Sources"] == "afad" and len(r.json()) == 1
    assert client.get("/earthquakes?source=afad").status_code == 502


@pytest.mark.parametrize("query", ["start=dün", "start=2026-12-10&end=2026-12-01", "source=kandilli", "minmag=99"])
def test_bad_input_is_refused(web, query):
    assert client.get(f"/earthquakes?{query}").status_code == 422
    assert not web.calls
