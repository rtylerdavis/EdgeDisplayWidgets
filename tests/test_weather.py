"""Tests for the WeatherModule (Open-Meteo client)."""

from __future__ import annotations

import httpx
import pytest

from backend.modules.base import clear_registry, register_module
from backend.modules.weather import OPEN_METEO_URL, WeatherModule


@pytest.fixture(autouse=True)
def _reset_registry():
    clear_registry()
    register_module(WeatherModule)
    yield
    clear_registry()


_FAKE_RESPONSE = {
    "current_units": {"temperature_2m": "°C", "wind_speed_10m": "km/h"},
    "hourly_units": {"precipitation_probability": "%"},
    "current": {
        "time": "2026-05-10T14:00",
        "temperature_2m": 18.4,
        "apparent_temperature": 17.0,
        "relative_humidity_2m": 62,
        "weather_code": 3,
        "wind_speed_10m": 12.5,
        "wind_direction_10m": 220,
        "is_day": 1,
    },
    "hourly": {
        "time": ["2026-05-10T14:00", "2026-05-10T15:00"],
        "temperature_2m": [18.4, 18.9],
        "weather_code": [3, 2],
        "precipitation_probability": [10, 5],
    },
    "daily": {
        "time": ["2026-05-10"],
        "temperature_2m_min": [11.2],
        "temperature_2m_max": [19.5],
        "weather_code": [3],
        "sunrise": ["2026-05-10T06:11"],
        "sunset": ["2026-05-10T20:42"],
    },
}


def _mock_transport(handler):
    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_poll_returns_normalised_payload(monkeypatch):
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        return httpx.Response(200, json=_FAKE_RESPONSE)

    transport = _mock_transport(handler)

    real_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("backend.modules.weather.httpx.AsyncClient", patched_client)

    mod = WeatherModule({
        "lat": 49.9667,
        "lon": 8.05,
        "name": "Ingelheim am Rhein",
        "interval": 600,
    })
    data = await mod.poll()

    assert data["available"] is True
    assert data["stale"] is False
    assert data["location"]["name"] == "Ingelheim am Rhein"
    assert data["location"]["lat"] == pytest.approx(49.9667)
    assert data["current"]["temperature"] == 18.4
    assert data["daily"]["temperature_max"] == [19.5]
    assert data["units"]["temperature"] == "°C"
    assert OPEN_METEO_URL in captured["url"]


def test_location_name_defaults_to_empty_string():
    mod = WeatherModule({})
    assert mod.location_name == ""


@pytest.mark.asyncio
async def test_poll_returns_stale_when_fetch_fails_after_success(monkeypatch):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(200, json=_FAKE_RESPONSE)
        return httpx.Response(503, json={"error": "down"})

    transport = _mock_transport(handler)
    real_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("backend.modules.weather.httpx.AsyncClient", patched_client)

    mod = WeatherModule({"lat": 1.0, "lon": 2.0})
    first = await mod.poll()
    assert first["stale"] is False
    assert first["current"]["temperature"] == 18.4

    second = await mod.poll()
    assert second["available"] is True
    assert second["stale"] is True
    assert "error" in second
    # Stale payload should still hold the previous numbers
    assert second["current"]["temperature"] == 18.4


@pytest.mark.asyncio
async def test_poll_unavailable_when_no_prior_success(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    transport = _mock_transport(handler)
    real_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("backend.modules.weather.httpx.AsyncClient", patched_client)

    mod = WeatherModule({})
    data = await mod.poll()
    assert data["available"] is False
    assert "error" in data


def test_metric_imperial_units_in_request_params():
    mod_metric = WeatherModule({"units": "metric"})
    p = mod_metric._params
    assert p["temperature_unit"] == "celsius"
    assert p["wind_speed_unit"] == "kmh"

    mod_imperial = WeatherModule({"units": "imperial"})
    p = mod_imperial._params
    assert p["temperature_unit"] == "fahrenheit"
    assert p["wind_speed_unit"] == "mph"


# ------------------------------------------------------------ place search

from backend.modules.weather import GEOCODING_URL, search_places  # noqa: E402

# Several towns of one name, as the geocoder answers: by size, a park among them.
_PLACES = {
    "results": [
        {"name": "Springfield", "admin1": "Missouri", "admin2": "Greene", "country": "United States",
         "country_code": "US", "latitude": 37.21533, "longitude": -93.29824, "timezone": "America/Chicago",
         "population": 169176, "feature_code": "PPLA2"},
        {"name": "Springfield", "admin1": "Massachusetts", "admin2": "Hampden", "country": "United States",
         "country_code": "US", "latitude": 42.10148, "longitude": -72.58981, "timezone": "America/New_York",
         "population": 155929, "feature_code": "PPLA2"},
        {"name": "Springfield Park", "admin1": "Illinois", "admin2": "Sangamon", "country": "United States",
         "country_code": "US", "latitude": 39.8, "longitude": -89.65, "timezone": "America/Chicago",
         "feature_code": "PRK"},
        {"name": "Springfield", "admin1": "Illinois", "admin2": "Sangamon", "country": "United States",
         "country_code": "US", "latitude": 39.80172, "longitude": -89.64371, "timezone": "America/Chicago",
         "population": 114230, "feature_code": "PPLA"},
    ]
}


@pytest.fixture
def geocoder(monkeypatch):
    """Answers every place search with `_PLACES` and records what was asked."""
    asked: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).startswith(GEOCODING_URL)
        asked.append(dict(request.url.params))
        return httpx.Response(200, json=_PLACES)

    real_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr("backend.modules.weather.httpx.AsyncClient", patched_client)
    return asked


@pytest.mark.asyncio
async def test_city_and_state_abbreviation_pick_the_right_one(geocoder):
    places = await search_places("Springfield, IL")
    assert geocoder[-1]["name"] == "Springfield"
    # The town first, the park after it, and no Springfield from another state.
    assert [p["label"] for p in places] == ["Springfield, IL", "Springfield Park, IL"]
    assert places[0]["lat"] == 39.8017 and places[0]["lon"] == -89.6437
    assert places[0]["timezone"] == "America/Chicago"


@pytest.mark.asyncio
async def test_state_written_out_or_abbreviated(geocoder):
    assert [p["admin1"] for p in await search_places("Springfield, Massachusetts")] == ["Massachusetts"]
    assert [p["admin1"] for p in await search_places("springfield, ma")] == ["Massachusetts"]
    # A county fits too, by its start from three letters on; two letters are
    # an abbreviation or nothing, so "gr" is not the start of Greene.
    assert [p["admin1"] for p in await search_places("Springfield, Gre")] == ["Missouri"]
    assert len(await search_places("Springfield, gr")) == 4


@pytest.mark.asyncio
async def test_postal_code_is_what_gets_searched(geocoder):
    places = await search_places("Springfield, IL, 62701")
    assert geocoder[-1]["name"] == "62701"
    assert places[0]["label"] == "Springfield, IL"
    await search_places("62701-1234")
    assert geocoder[-1]["name"] == "62701"


@pytest.mark.asyncio
async def test_unqualified_name_lists_towns_before_other_places(geocoder):
    places = await search_places("Springfield")
    # The geocoder's order among the towns, the park last.
    assert [p["label"] for p in places] == [
        "Springfield, MO",
        "Springfield, MA",
        "Springfield, IL",
        "Springfield Park, IL",
    ]


@pytest.mark.asyncio
async def test_a_qualifier_nothing_fits_does_not_empty_the_list(geocoder):
    assert len(await search_places("Springfield, TX")) == 4


@pytest.mark.asyncio
async def test_too_short_asks_nothing(geocoder):
    assert await search_places("a") == []
    assert await search_places(" , ") == []
    assert geocoder == []


def test_places_route(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from backend import main as main_mod

    seen: dict[str, str] = {}

    async def fake_search(query: str, language: str = "en", limit: int = 8):
        seen.update(query=query, language=language)
        return [{"label": "Springfield, IL", "lat": 39.8017, "lon": -89.6437}]

    monkeypatch.setattr(main_mod, "search_places", fake_search)
    monkeypatch.setattr(main_mod, "LOCAL_CONFIG", tmp_path / "config.local.yaml")
    cfg = tmp_path / "c.yaml"
    cfg.write_text("server: { host: 127.0.0.1, port: 8765 }\nmodules: {}\npages: []\n")
    with TestClient(main_mod.create_app(cfg)) as client:
        r = client.get("/api/weather/places", params={"q": " Springfield, IL ", "lang": "xx-evil"})
        assert r.status_code == 200
        assert r.json()["results"][0]["label"] == "Springfield, IL"
    assert seen == {"query": "Springfield, IL", "language": "en"}
