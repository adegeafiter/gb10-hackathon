import io
from typing import List, Set
from urllib.parse import urljoin

import requests
import numpy as np
import cv2
from ultralytics import YOLO
from bs4 import BeautifulSoup


# Lazy-load YOLO model
_yolo_model = None


def _get_yolo_model():
    global _yolo_model
    if _yolo_model is None:
        # tiny model is enough for hackathon
        _yolo_model = YOLO("yolov8n.pt")
    return _yolo_model


def _unwrap_data(obj):
    if isinstance(obj, dict) and "data" in obj:
        return obj["data"]
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and "data" in obj[0]:
        return obj[0]["data"]
    return obj


def _download_image(url: str):
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    image_bytes = np.frombuffer(resp.content, np.uint8)
    img = cv2.imdecode(image_bytes, cv2.IMREAD_COLOR)
    return img


def _extract_image_from_page(page_url: str) -> str | None:
    """
    Fallback for Yosemite webcams that only expose a HTML page.
    We grab the first reasonable <img> src from the page.
    """
    try:
        resp = requests.get(page_url, timeout=10)
        resp.raise_for_status()
    except Exception:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    # Collect candidate image URLs
    candidates = []
    for img in soup.find_all("img"):
        src = img.get("src") or ""
        if not src:
            continue
        lower = src.lower()
        if any(ext in lower for ext in [".jpg", ".jpeg", ".png"]):
            candidates.append(src)

    if not candidates:
        return None

    # Take first candidate and make it absolute
    raw_src = candidates[0]

    # Fix weird double-host issue if it ever appears
    if "https://www.nps.govhttps://" in raw_src:
        raw_src = raw_src.split("https://www.nps.gov")[-1]
        if not raw_src.startswith("http"):
            raw_src = "https://www.nps.gov" + raw_src

    full_url = urljoin(page_url, raw_src)
    return full_url


def _analyze_image_with_yolo(img) -> List[str]:
    model = _get_yolo_model()
    results = model(img, verbose=False)[0]

    names = results.names
    counts = {}
    for box in results.boxes:
        cls_id = int(box.cls[0])
        cls_name = names.get(cls_id, str(cls_id))
        counts[cls_name] = counts.get(cls_name, 0) + 1

    tags: Set[str] = set()

    people = counts.get("person", 0)
    cars = counts.get("car", 0) + counts.get("truck", 0) + counts.get("bus", 0)

    if people >= 15 or cars >= 20:
        tags.add("crowded")
    elif people >= 1 or cars >= 5:
        tags.add("some_visitors")
    else:
        tags.add("low_activity")

    return list(tags)


def analyze_webcams(webcams_raw, max_images: int = 50) -> List[str]:
    """
    Main function for perception agent.

    1) Use `images[0].url` if present.
    2) Otherwise fetch webcam HTML page and extract a snapshot <img>.
    3) Run YOLO and aggregate tags.
    """
    webcams = _unwrap_data(webcams_raw) or []
    tags: Set[str] = set()

    for cam in webcams[:max_images]:
        image_url = None

        # 1) Try images array from API
        images = cam.get("images") or []
        if images:
            image_url = images[0].get("url")

        # 2) Fallback: parse webcam page
        if not image_url:
            page_url = cam.get("url")
            if page_url:
                image_url = _extract_image_from_page(page_url)

        if not image_url:
            continue

        try:
            img = _download_image(image_url)
            if img is None:
                continue
            img_tags = _analyze_image_with_yolo(img)
            tags.update(img_tags)
        except Exception:
            tags.add("webcam_error")

    if not tags:
        tags.add("no_webcam_data")

    return list(tags)
