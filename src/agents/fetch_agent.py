import requests

API_KEY = "ZXwp2OezD1kPOAZI5ymMvI045tWukhnulMKygesn"  # for hackathon; later move to env var
BASE_URL = "https://developer.nps.gov/api/v1"


def _get(path, params=None):
    if params is None:
        params = {}
    params = dict(params)
    params["api_key"] = API_KEY

    resp = requests.get(f"{BASE_URL}/{path}", params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def fetch_parks(park_code: str):
    return _get("parks", {"parkCode": park_code})


def fetch_alerts(park_code: str):
    return _get("alerts", {"parkCode": park_code})


def fetch_webcams(park_code: str):
    return _get("webcams", {"parkCode": park_code})


def fetch_roadevents(park_code: str):
    data = _get("roadevents", {"parkCode": park_code})
    # roadevents often returns a list with one FeatureCollection
    if isinstance(data, list) and data:
        return data[0]
    return data


def fetch_all(park_code: str):
    """
    Main function other modules will call.
    """
    parks = fetch_parks(park_code)
    alerts = fetch_alerts(park_code)
    webcams = fetch_webcams(park_code)
    roadevents = fetch_roadevents(park_code)

    return {
        "parks": parks,
        "alerts": alerts,
        "webcams": webcams,
        "roadevents": roadevents,
    }