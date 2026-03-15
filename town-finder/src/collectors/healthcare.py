from __future__ import annotations

"""
Healthcare collector — uses CMS Hospital General Information public dataset.
Downloads once at setup time; reads from local CSV cache on subsequent runs.

Scores based on:
- Number of hospitals within 30 miles
- Average CMS quality rating (1-5 stars) of hospitals within 30 miles
- Distance to nearest 4+ star hospital
"""
import os
import math
import csv
import requests
import io

DATA_FILE_ENV = None  # will be set from config


def _haversine(lat1, lon1, lat2, lon2):
    R = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _load_hospitals(csv_path: str) -> list[dict]:
    """Load and parse the CMS hospital CSV file."""
    hospitals = []
    try:
        with open(csv_path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    lat = float(row.get("Latitude") or row.get("LAT") or 0)
                    lon = float(row.get("Longitude") or row.get("LON") or 0)
                    if not lat or not lon:
                        continue
                    rating_raw = row.get("Hospital overall rating") or row.get("OVERALL_QUALITY_STAR_RATING") or ""
                    try:
                        rating = int(rating_raw.strip())
                    except (ValueError, TypeError):
                        rating = None
                    hospitals.append({
                        "name": row.get("Hospital Name") or row.get("FACILITY_NAME") or "",
                        "city": row.get("City") or row.get("CITY") or "",
                        "state": row.get("State") or row.get("STATE") or "",
                        "lat": lat,
                        "lon": lon,
                        "rating": rating,
                        "type": row.get("Hospital Type") or "",
                    })
                except Exception:
                    continue
    except Exception:
        return []
    return hospitals


def _download_hospitals() -> list[dict]:
    """Try to fetch CMS hospital data directly from CMS API."""
    try:
        # CMS FHIR / open data endpoint for hospital general information
        url = "https://data.cms.gov/provider-data/api/1/datastore/query/xubh-q36u/0"
        params = {"limit": 5000, "offset": 0}
        hospitals = []
        while True:
            r = requests.get(url, params=params, timeout=30)
            r.raise_for_status()
            data = r.json()
            results = data.get("results", [])
            if not results:
                break
            for row in results:
                try:
                    lat = float(row.get("lat") or row.get("latitude") or 0)
                    lon = float(row.get("lng") or row.get("longitude") or 0)
                    if not lat or not lon:
                        continue
                    rating_raw = str(row.get("hospital_overall_rating") or "")
                    try:
                        rating = int(rating_raw.strip())
                    except (ValueError, TypeError):
                        rating = None
                    hospitals.append({
                        "name": row.get("facility_name") or "",
                        "city": row.get("city") or "",
                        "state": row.get("state") or "",
                        "lat": lat,
                        "lon": lon,
                        "rating": rating,
                        "type": row.get("hospital_type") or "",
                    })
                except Exception:
                    continue
            params["offset"] += len(results)
            if len(results) < 5000:
                break
        return hospitals
    except Exception:
        return []


_HOSPITALS_CACHE: list[dict] | None = None


def _get_hospitals() -> list[dict]:
    global _HOSPITALS_CACHE
    if _HOSPITALS_CACHE is not None:
        return _HOSPITALS_CACHE

    # Try local CSV first
    try:
        from config import CMS_HOSPITAL_FILE
        csv_path = CMS_HOSPITAL_FILE
    except ImportError:
        csv_path = None

    if csv_path and os.path.exists(csv_path):
        _HOSPITALS_CACHE = _load_hospitals(csv_path)
        if _HOSPITALS_CACHE:
            return _HOSPITALS_CACHE

    # Try downloading from CMS API
    _HOSPITALS_CACHE = _download_hospitals()
    return _HOSPITALS_CACHE


def _score_healthcare(hospitals_nearby: list[dict], nearest_good_miles: float) -> tuple[float, float, float]:
    """
    Score 0-10 based on hospital count, quality, and proximity.
    Returns (overall_score, access_score, quality_score).
    """
    total = len(hospitals_nearby)
    if total == 0:
        return 2.0, 1.0, 1.0

    rated = [h for h in hospitals_nearby if h["rating"] is not None]
    avg_rating = sum(h["rating"] for h in rated) / len(rated) if rated else 2.5

    # Count score (0-4)
    if total >= 5:
        count_s = 4.0
    elif total >= 3:
        count_s = 3.0
    elif total >= 2:
        count_s = 2.0
    else:
        count_s = 1.0

    # Quality score (0-4): avg rating maps 1-5 → 0-4
    quality_s = (avg_rating - 1) / 4 * 4

    # Proximity to good hospital (0-2)
    if nearest_good_miles <= 15:
        prox_s = 2.0
    elif nearest_good_miles <= 30:
        prox_s = 1.5
    elif nearest_good_miles <= 60:
        prox_s = 1.0
    elif nearest_good_miles <= 100:
        prox_s = 0.5
    else:
        prox_s = 0.0

    # Access score (0-10): count + proximity weighted
    access_score = round(min(10, (count_s + prox_s) / 6 * 10), 1)

    # Quality score (0-10): avg CMS rating → 0-10
    quality_score = round(min(10, quality_s / 4 * 10), 1)

    total_score = count_s + quality_s + prox_s
    return round(min(10, total_score), 2), access_score, quality_score


def collect(town: dict, radius_miles: float = 30) -> dict:
    """
    Collect healthcare data for a town.

    Args:
        town: Town dict from candidates.json
        radius_miles: Search radius for hospitals

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    hospitals = _get_hospitals()
    lat = town["lat"]
    lon = town["lon"]

    if not hospitals:
        # No data — use fallback based on metro size
        metro_pop = town.get("metro", {}).get("population", 0)
        if metro_pop > 300000:
            fallback = 7.5
        elif metro_pop > 100000:
            fallback = 6.5
        elif metro_pop > 50000:
            fallback = 5.5
        else:
            fallback = 4.5
        return {
            "score": fallback,
            "raw": {"note": "No hospital data available; estimated from metro size"},
            "source": "Estimated",
            "error": "CMS hospital data not available",
        }

    # Find hospitals within radius
    nearby = []
    for h in hospitals:
        d = _haversine(lat, lon, h["lat"], h["lon"])
        if d <= radius_miles:
            nearby.append({**h, "distance_miles": round(d, 1)})

    nearby.sort(key=lambda x: x["distance_miles"])

    # Find nearest 4+ star hospital (may be outside main radius)
    good_hospitals = []
    for h in hospitals:
        if h.get("rating") and h["rating"] >= 4:
            d = _haversine(lat, lon, h["lat"], h["lon"])
            good_hospitals.append((d, h))
    good_hospitals.sort(key=lambda x: x[0])

    nearest_good_miles = good_hospitals[0][0] if good_hospitals else 999

    score, access_score, quality_score = _score_healthcare(nearby, nearest_good_miles)

    return {
        "score": score,
        "raw": {
            "hospitals_within_30mi": len(nearby),
            "nearest_hospital_miles": nearby[0]["distance_miles"] if nearby else None,
            "nearest_hospital_name": nearby[0]["name"] if nearby else None,
            "nearest_4star_hospital_miles": round(nearest_good_miles, 1),
            "nearest_4star_name": good_hospitals[0][1]["name"] if good_hospitals else None,
            "avg_rating_nearby": round(
                sum(h["rating"] for h in nearby if h.get("rating")) /
                max(1, sum(1 for h in nearby if h.get("rating"))), 2
            ),
            "access_score": access_score,
            "quality_score": quality_score,
            "top_hospitals": [
                {k: v for k, v in h.items() if k in ("name", "city", "rating", "distance_miles")}
                for h in nearby[:5]
            ],
        },
        "source": "CMS Hospital General Information",
        "error": None,
    }
