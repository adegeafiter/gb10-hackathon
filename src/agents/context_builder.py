import datetime as dt


def _unwrap_data(obj):
    """
    NPS usually wraps results as {"data": [...]}
    This makes the code robust to dict/list variants.
    """
    if isinstance(obj, dict) and "data" in obj:
        return obj["data"]
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and "data" in obj[0]:
        return obj[0]["data"]
    return obj


def _normalize_alerts(alerts_raw):
    severity_map = {
        "danger": 3,
        "closure": 3,
        "caution": 2,
        "information": 1
    }

    alerts_list = _unwrap_data(alerts_raw) or []

    norm = []
    for a in alerts_list:
        raw_cat = (a.get("category") or "")
        category = raw_cat.lower()

        if "closure" in category:
            sev = 3
        else:
            sev = severity_map.get(category, 1)

        norm.append(
            {
                "id": a.get("id"),
                "title": a.get("title"),
                "parkCode": a.get("parkCode"),
                "category": raw_cat,
                "description": a.get("description"),
                "severity_score": sev,
                "lastIndexedDate": a.get("lastIndexedDate"),
            }
        )
    return norm

def _normalize_roadevents(roads_raw):
    """
    roadevents is a FeatureCollection, different from the others.
    """
    if not isinstance(roads_raw, dict):
        return []

    features = roads_raw.get("features") or []
    norm = []
    for f in features:
        props = (f or {}).get("properties", {})
        core = props.get("core_details", {})
        desc = core.get("description", "") or ""
        name = core.get("name", "") or ""
        vehicle_impact = props.get("vehicle_impact", "") or ""

        text = (name + " " + desc + " " + vehicle_impact).lower()
        is_closure = "closed" in text or "closure" in text

        norm.append(
            {
                "id": f.get("id"),
                "name": name,
                "description": desc,
                "vehicle_impact": vehicle_impact,
                "is_closure": is_closure,
            }
        )
    return norm


def build_context(park_raw, alerts_raw, roads_raw, webcam_tags=None, weather=None):
    """
    Main function.

    Inputs:
      - park_raw: /parks response from Fetch Agent
      - alerts_raw: /alerts response
      - roads_raw: /roadevents response
      - webcam_tags: list of strings (from perception agent)
      - weather: dict (from weather client)

    Output:
      - context dict ready for the LLM.
    """
    webcam_tags = webcam_tags or []
    weather = weather or {}

    parks_list = _unwrap_data(park_raw) or []
    if not parks_list:
        raise ValueError("No park data found")

    park = parks_list[0]

    alerts = _normalize_alerts(alerts_raw)
    roads = _normalize_roadevents(roads_raw)

    total_alerts = len(alerts)
    total_roads = len(roads)
    road_closures = sum(1 for r in roads if r["is_closure"])

    avg_severity = 0
    if alerts:
        avg_severity = sum(a["severity_score"] for a in alerts) / len(alerts)

    top_alerts = sorted(alerts, key=lambda x: x["severity_score"], reverse=True)[:5]

    context = {
        "generated_at": dt.datetime.utcnow().isoformat() + "Z",
        "park": {
            "name": park.get("fullName") or park.get("name"),
            "code": park.get("parkCode"),
            "state": park.get("states"),
            "latLong": park.get("latLong"),
        },
        "stats": {
            "total_alerts": total_alerts,
            "total_roadevents": total_roads,
            "road_closures": road_closures,
            "avg_alert_severity": avg_severity,
        },
        "top_alerts": [
            {
                "title": a["title"],
                "category": a["category"],
                "severity_score": a["severity_score"],
                "short_description": (a["description"] or "")[:280],
            }
            for a in top_alerts
        ],
        "webcam_tags": webcam_tags,
        "weather": weather,
    }

    return context
