import sys
import os
import json
import time
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

# ----------------------------------------------------------------------
# Paths and imports
# ----------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = DATA_DIR / "parks"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Make sure we can import from src/
sys.path.append(str(PROJECT_ROOT))
sys.path.append(str(PROJECT_ROOT / "src"))

# Agents
from src.agents.fetch_agent import fetch_all
from src.agents.perception_agent import analyze_webcams
from src.agents.context_builder import build_context
from src.agents.weather_agent import fetch_weather_for_park

# ----------------------------------------------------------------------
# NPS API configuration
# ----------------------------------------------------------------------

API_KEY = os.getenv(
    "NPS_API_KEY",
    "7ASgbLAd8tOntzni4cEqWeXhvUL4UrNkdzvnkNFm"  # your existing key
)
BASE = "https://developer.nps.gov/api/v1"


# ----------------------------------------------------------------------
# Park code helpers
# ----------------------------------------------------------------------

def get_all_park_codes() -> list[str]:
    """
    Fetch all park codes from the NPS /parks endpoint.
    Used only if you want the full list, not required for daily run.
    """
    url = f"{BASE}/parks?limit=600&api_key={API_KEY}"
    resp = requests.get(url)
    resp.raise_for_status()
    data = resp.json()

    codes = []
    for p in data.get("data", []):
        code = p.get("parkCode")
        if code and isinstance(code, str):
            codes.append(code)

    return sorted(list(set(codes)))


# 63 official US National Parks (NPS parkCode)
NATIONAL_PARK_CODES = [
    "acad",  # Acadia
    "npsa",  # American Samoa
    "arch",  # Arches
    "badl",  # Badlands
    "bibe",  # Big Bend
    "bisc",  # Biscayne
    "blca",  # Black Canyon of the Gunnison
    "brca",  # Bryce Canyon
    "cany",  # Canyonlands
    "care",  # Capitol Reef
    "cave",  # Carlsbad Caverns
    "chis",  # Channel Islands
    "cong",  # Congaree
    "crla",  # Crater Lake
    "cuva",  # Cuyahoga Valley
    "deva",  # Death Valley
    "dena",  # Denali
    "drto",  # Dry Tortugas
    "ever",  # Everglades
    "gaar",  # Gates of the Arctic
    "jeff",  # Gateway Arch
    "glac",  # Glacier
    "glba",  # Glacier Bay
    "grca",  # Grand Canyon
    "grte",  # Grand Teton
    "grba",  # Great Basin
    "grsa",  # Great Sand Dunes
    "grsm",  # Great Smoky Mountains
    "gumo",  # Guadalupe Mountains
    "hale",  # Haleakalā
    "havo",  # Hawaiʻi Volcanoes
    "hosp",  # Hot Springs
    "indu",  # Indiana Dunes
    "isro",  # Isle Royale
    "jotr",  # Joshua Tree
    "katm",  # Katmai
    "kefj",  # Kenai Fjords
    "kova",  # Kobuk Valley
    "lacl",  # Lake Clark
    "lavo",  # Lassen Volcanic
    "maca",  # Mammoth Cave
    "meve",  # Mesa Verde
    "mora",  # Mount Rainier
    "neri",  # New River Gorge
    "noca",  # North Cascades
    "olym",  # Olympic
    "pefo",  # Petrified Forest
    "pinn",  # Pinnacles
    "redw",  # Redwood
    "romo",  # Rocky Mountain
    "sagu",  # Saguaro
    "seki",  # Sequoia & Kings Canyon
    "shen",  # Shenandoah
    "thro",  # Theodore Roosevelt
    "viis",  # Virgin Islands
    "voya",  # Voyageurs
    "whsa",  # White Sands
    "wica",  # Wind Cave
    "wrst",  # Wrangell–St. Elias
    "yell",  # Yellowstone
    "yose",  # Yosemite
    "zion",  # Zion
]


# ----------------------------------------------------------------------
# Core building blocks
# ----------------------------------------------------------------------

def build_and_save_context(park_code: str) -> Path:
    """
    Fetch data for a single park and write its context to data/parks/{code}.json.
    Returns the path of the written JSON file.
    """
    raw = fetch_all(park_code)
    webcam_tags = analyze_webcams(raw["webcams"], max_images=50)
    weather = fetch_weather_for_park(raw["parks"])

    context = build_context(
        park_raw=raw["parks"],
        alerts_raw=raw["alerts"],
        roads_raw=raw["roadevents"],
        webcam_tags=webcam_tags,
        weather=weather,
    )
    # Timestamp for this park
    context["fetched_at"] = datetime.now(timezone.utc).isoformat()

    out_path = OUTPUT_DIR / f"{park_code}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(context, f, indent=2)

    return out_path


def fetch_all_national_parks(
    park_codes: list[str] | None = None,
    max_workers: int = 10,
    delay: float = 0.4,
) -> tuple[list[Path], list[str]]:
    """
    Run the fetch pipeline for all selected park codes in parallel.
    Returns (successful_paths, failed_codes).
    """
    if park_codes is None:
        park_codes = NATIONAL_PARK_CODES

    paths: list[Path] = []
    failed: list[str] = []

    def worker(code: str):
        time.sleep(delay)
        try:
            path = build_and_save_context(code)
            return "ok", code, path
        except Exception as e:
            return "fail", code, str(e)

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = {ex.submit(worker, code): code for code in park_codes}

        for i, fut in enumerate(as_completed(futures), start=1):
            status, code, payload = fut.result()
            total = len(park_codes)
            if status == "ok":
                print(f"[{i}/{total}] Saved: {code}")
                paths.append(payload)
            else:
                print(f"[{i}/{total}] FAILED: {code} → {payload}")
                failed.append(code)

    return paths, failed


def merge_parks_to_single_json(
    input_dir: Path = OUTPUT_DIR,
    output_file: Path | None = None,
) -> Path:
    """
    Merge all per-park JSON files under input_dir into a single JSON object.
    Returns the path to the merged JSON file.
    """
    if output_file is None:
        output_file = DATA_DIR / "national_parks.json"

    merged: dict[str, dict] = {}

    for path in sorted(input_dir.glob("*.json")):
        park_code = path.stem  # filename without .json
        with open(path, "r", encoding="utf-8") as f:
            merged[park_code] = json.load(f)

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2)

    return output_file


def build_markdown_from_json(
    json_path: Path,
    md_path: Path | None = None,
) -> Path:
    """
    Convert the merged JSON file into a markdown document summarizing
    all parks (the 'National Parks Situational Context').
    Returns the path to the markdown file.
    """
    if md_path is None:
        md_path = DATA_DIR / "national_parks.md"

    with open(json_path, "r", encoding="utf-8") as f:
        parks = json.load(f)

    lines: list[str] = []
    lines.append("# National Parks Situational Context\n")

    for code, ctx in parks.items():
        park = ctx.get("park", {})
        stats = ctx.get("stats", {})
        alerts = ctx.get("top_alerts", [])
        webcam_tags = ctx.get("webcam_tags", [])
        weather = ctx.get("weather", {})
        ts = ctx.get("fetched_at") or ctx.get("generated_at")

        lines.append(f"## {park.get('name', 'Unknown park')} ({code.upper()})")
        if ts:
            lines.append(f"_Data fetched at: {ts}_\n")

        lines.append(f"- State: {park.get('state', 'N/A')}")
        lines.append(f"- Location: {park.get('latLong', 'N/A')}")
        lines.append(
            "- Alerts: {alerts}, Road events: {roads}, "
            "Road closures: {closures}, Avg alert severity: {avg}".format(
                alerts=stats.get("total_alerts", 0),
                roads=stats.get("total_roadevents", 0),
                closures=stats.get("road_closures", 0),
                avg=stats.get("avg_alert_severity", "N/A"),
            )
        )
        lines.append(
            f"- Webcam tags: {', '.join(webcam_tags) if webcam_tags else 'none'}"
        )
        if weather:
            lines.append(
                f"- Weather: {weather.get('temperature_c', 'N/A')}°C, "
                f"{weather.get('conditions', 'N/A')}"
            )

        if alerts:
            lines.append("\nTop alerts:")
            for a in alerts:
                lines.append(
                    f"- **{a.get('title', 'No title')}** "
                    f"({a.get('category', 'Unknown')}, "
                    f"severity {a.get('severity_score', 'N/A')}): "
                    f"{a.get('short_description', '')[:300]}..."
                )

        lines.append("\n---\n")

    md_text = "\n".join(lines)

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_text)

    return md_path


# ----------------------------------------------------------------------
# Main entry point for Streamlit or CLI
# ----------------------------------------------------------------------

def generate_national_parks_context() -> str:
    """
    Full pipeline:
      1. Fetch + build context for all NATIONAL_PARK_CODES into data/parks/*.json
      2. Merge into data/national_parks.json
      3. Render data/national_parks.md

    Returns the path (string) to the markdown file.
    """
    print("=== Fetching all national parks data ===")
    paths, failed = fetch_all_national_parks()

    print(f"Fetched {len(paths)} parks, {len(failed)} failures.")
    if failed:
        print("Failed park codes:", ", ".join(failed))

    print("=== Merging per-park JSON files ===")
    json_path = merge_parks_to_single_json()

    print("=== Building markdown briefing ===")
    md_path = build_markdown_from_json(json_path)

    print(f"Done. Markdown written to {md_path}")
    return str(md_path)


if __name__ == "__main__":
    # For quick manual test:
    generate_national_parks_context()
