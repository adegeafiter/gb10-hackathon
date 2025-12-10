import math
from typing import Dict, Any


def compute_risk_index(context: Dict[str, Any]) -> int:
    """
    Simple deterministic risk score 0–100 based on:
      - alert severity
      - road closures
      - webcam activity
      - weather (if provided)
    """
    stats = context.get("stats", {})
    alerts = context.get("top_alerts", [])
    webcam_tags = context.get("webcam_tags", []) or []
    weather = context.get("weather", {}) or {}

    base = 10

    # alerts
    avg_sev = stats.get("avg_alert_severity", 0) or 0
    total_alerts = stats.get("total_alerts", 0) or 0
    base += avg_sev * 15                     # 0–45
    base += min(total_alerts, 5) * 4         # max +20

    # road events
    road_closures = stats.get("road_closures", 0) or 0
    base += min(road_closures, 5) * 6        # max +30

    # webcam tags
    if "crowded" in webcam_tags:
        base += 15
    elif "some_visitors" in webcam_tags:
        base += 5

    # weather
    temp_c = weather.get("temperature_c")
    cond = (weather.get("conditions") or "").lower()

    if isinstance(temp_c, (int, float)):
        if temp_c <= -5 or temp_c >= 35:
            base += 10
        elif temp_c <= 0 or temp_c >= 30:
            base += 5

    if any(k in cond for k in ["storm", "snow", "blizzard", "ice"]):
        base += 15
    elif any(k in cond for k in ["rain", "wind"]):
        base += 7

    # clamp 0–100
    base = max(0, min(100, int(round(base))))
    return base


def risk_level(score: int) -> str:
    if score >= 75:
        return "High"
    if score >= 40:
        return "Moderate"
    return "Low"


def build_ranger_prompt(context: Dict[str, Any], risk_score: int) -> str:
    """
    Build a single text prompt for gpt-oss-20b (or any LLM).
    The model is asked to output ONLY JSON.
    """
    park = context.get("park", {})
    stats = context.get("stats", {})
    top_alerts = context.get("top_alerts", [])
    webcam_tags = context.get("webcam_tags", [])
    weather = context.get("weather", {})

    lvl = risk_level(risk_score)

    return f"""
You are a professional National Park ranger and safety communicator.

You receive structured context about a single park and must generate:
1) An overall risk index explanation.
2) The top 3 actionable risks.
3) A concise 30-second spoken-style briefing for visitors.
4) A structured JSON object ONLY, no extra text.

Park context (JSON):
- park: {park}
- stats: {stats}
- top_alerts: {top_alerts}
- webcam_tags: {webcam_tags}
- weather: {weather}
- precomputed_risk_index: {risk_score}
- precomputed_risk_level: "{lvl}"

Instructions:
- Treat closures and safety-related alerts as most important.
- Use webcam_tags as ground truth for actual on-the-ground crowding/activity.
- Use weather information to adjust emphasis (e.g., snow, storms, heat).
- Be practical and specific in your recommendations (e.g., "avoid X road", "carry tire chains", "start before 9am").
- The "briefing" should sound like something a ranger would say out loud in about 30 seconds.

You MUST respond with valid, minified JSON in this exact schema:

{{
  "park": {{
    "name": string,
    "code": string
  }},
  "risk_index": integer,  // 0-100, you may slightly adjust from precomputed value
  "risk_level": "Low" | "Moderate" | "High",
  "top_risks": [
    {{
      "title": string,
      "category": string,
      "severity": "Low" | "Moderate" | "High",
      "reason": string,
      "recommendation": string
    }}
  ],
  "summary_briefing": string,    // ~2-4 sentences, 30 seconds spoken
  "operational_recommendations": [
    string  // short bullet-style sentences
  ]
}}

Do not include any explanation outside of this JSON.
If information is missing, make reasonable, conservative assumptions.
""".strip()


def prepare_llm_input(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Helper used by the app:
    - compute risk score
    - build prompt

    Returns a dict with:
      - risk_index
      - risk_level
      - prompt
    """
    score = compute_risk_index(context)
    lvl = risk_level(score)
    prompt = build_ranger_prompt(context, score)
    return {
        "risk_index": score,
        "risk_level": lvl,
        "prompt": prompt,
    }
