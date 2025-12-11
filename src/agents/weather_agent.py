# src/agents/weather_agent.py
import requests

NWS_BASE = "https://api.weather.gov"


def _parse_lat_long(lat_long_str: str):
    """
    NPS format example: 'lat:37.8651, long:-119.5383'
    Returns (lat, lon) as floats or None.
    """
    if not lat_long_str:
        return None

    try:
        # remove labels, then split on comma
        cleaned = lat_long_str.replace("lat:", "").replace("long:", "")
        parts = cleaned.split(",")
        lat = float(parts[0])
        lon = float(parts[1])
        return lat, lon
    except Exception:
        return None


def _unwrap_park(park_raw: dict):
    """
    Same logic as in context_builder: get the first park object from /parks.
    """
    data = park_raw.get("data")
    if isinstance(data, list):
        if not data:
            return None
        return data[0]
    if isinstance(park_raw, dict):
        return park_raw
    return None


def fetch_weather_for_park(park_raw: dict) -> dict:
    """
    Input: raw /parks JSON from fetch_agent.fetch_parks or fetch_all()["parks"]
    Output: dict with keys used in build_context and ranger_agent:
        - temperature_c
        - conditions
        - wind
        - wind_direction
    """
    park = _unwrap_park(park_raw)
    if not park:
        return {}

    lat_long_str = park.get("latLong")
    coords = _parse_lat_long(lat_long_str)
    if not coords:
        return {}

    lat, lon = coords

    # 1) Get forecast URL from NWS points endpoint
    meta = requests.get(f"{NWS_BASE}/points/{lat},{lon}", timeout=10).json()
    forecast_url = meta["properties"]["forecast"]

    # 2) Get forecast and take the first period (today / current)
    forecast = requests.get(forecast_url, timeout=10).json()
    periods = forecast["properties"]["periods"]
    today = periods[0]

    temp_f = today["temperature"]
    temp_c = (temp_f - 32) * 5.0 / 9.0

    return {
        "temperature_c": temp_c,
        "conditions": today["shortForecast"],
        "wind": today["windSpeed"],
        "wind_direction": today["windDirection"],
        "source": "nws",
    }
