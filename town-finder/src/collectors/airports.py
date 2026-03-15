"""
Airport & city access collector — pure calculation using data embedded in candidates.json.
No external API calls needed.

Scores:
- Distance to nearest commercial airport (major or regional with commercial service)
- Distance to nearest major metro area (200k+ population)
- Weekend trip potential: counts National Parks, state parks, and major landmarks within 150 miles
"""
import math
import requests


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in miles."""
    R = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _score_airport_distance(miles: float) -> float:
    """Score airport proximity 0-10. User wants within 45 min (~35-45 mi)."""
    if miles <= 20:
        return 10.0
    elif miles <= 35:
        return 9.0
    elif miles <= 45:
        return 8.0
    elif miles <= 60:
        return 6.5
    elif miles <= 80:
        return 4.5
    elif miles <= 110:
        return 2.5
    else:
        return max(0, 1.0 - (miles - 110) / 100)


def _score_metro_distance(miles: float, metro_pop: int) -> float:
    """Score city proximity. User wants big-city access without living in the city."""
    # Ideal: 20-50 miles from a real city
    if metro_pop < 50000:
        scale = 0.6  # small city is less valuable
    elif metro_pop < 200000:
        scale = 0.8
    else:
        scale = 1.0

    if miles < 10:
        base = 5.0  # too close to city = loses small-town feel
    elif miles <= 25:
        base = 7.5
    elif miles <= 50:
        base = 10.0
    elif miles <= 75:
        base = 7.5
    elif miles <= 100:
        base = 5.0
    else:
        base = max(0, 3.0 - (miles - 100) / 100 * 3)

    return round(base * scale, 2)


def _count_weekend_destinations(lat: float, lon: float) -> int:
    """Query OSM for National Parks and major natural landmarks within 150 miles."""
    try:
        radius_m = 241402  # 150 miles
        query = f"""
[out:json][timeout:25];
(
  node["boundary"="national_park"](around:{radius_m},{lat},{lon});
  way["boundary"="national_park"](around:{radius_m},{lat},{lon});
  relation["boundary"="national_park"](around:{radius_m},{lat},{lon});
  node["leisure"="nature_reserve"](around:{radius_m},{lat},{lon});
  node["tourism"~"attraction|museum|viewpoint"](around:{radius_m},{lat},{lon});
);
out count;
"""
        r = requests.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": query},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        elements = data.get("elements", [])
        if elements and "tags" in elements[0]:
            return int(elements[0]["tags"].get("total", 0))
        return len(elements)
    except Exception:
        return 0


def _score_weekend_destinations(count: int) -> float:
    if count <= 0:
        return 2.0
    elif count <= 5:
        return 4.0 + count * 0.4
    elif count <= 15:
        return 6.0 + (count - 5) * 0.2
    elif count <= 30:
        return 8.0 + (count - 15) * 0.1
    else:
        return 10.0


def collect(town: dict, fetch_weekend: bool = False) -> dict:
    """
    Collect airport & city access data for a town.

    Args:
        town: Town dict from candidates.json
        fetch_weekend: If True, query OSM for weekend destinations (adds API call).

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    lat = town["lat"]
    lon = town["lon"]
    metro = town.get("metro", {})
    airport = town.get("major_airport", {})

    # ── Airport distance ──────────────────────────────────────────
    if airport.get("distance_miles"):
        airport_miles = airport["distance_miles"]
    elif airport.get("lat") and airport.get("lon"):
        airport_miles = _haversine(lat, lon, airport["lat"], airport["lon"])
    else:
        airport_miles = 999

    # ── Metro distance ────────────────────────────────────────────
    if metro.get("distance_miles"):
        metro_miles = metro["distance_miles"]
    elif metro.get("lat") and metro.get("lon"):
        metro_miles = _haversine(lat, lon, metro["lat"], metro["lon"])
    else:
        metro_miles = 999

    metro_pop = metro.get("population", 0)

    # ── Weekend destinations ──────────────────────────────────────
    if fetch_weekend:
        weekend_count = _count_weekend_destinations(lat, lon)
        weekend_score = _score_weekend_destinations(weekend_count)
    else:
        weekend_count = None
        weekend_score = None

    airport_score = _score_airport_distance(airport_miles)
    metro_score = _score_metro_distance(metro_miles, metro_pop)

    # Combined city-access score (airport 40%, metro 60%)
    city_access_score = round(airport_score * 0.4 + metro_score * 0.6, 2)

    raw = {
        "airport_code": airport.get("code", "N/A"),
        "airport_name": airport.get("name", ""),
        "airport_distance_miles": round(airport_miles, 1),
        "airport_score": airport_score,
        "metro_name": metro.get("name", ""),
        "metro_population": metro_pop,
        "metro_distance_miles": round(metro_miles, 1),
        "metro_score": metro_score,
        "weekend_destinations_count": weekend_count,
        "weekend_score": weekend_score,
    }

    return {
        "score": city_access_score,
        "raw": raw,
        "weekend_score": weekend_score,
        "source": "Calculated from candidates.json data",
        "error": None,
    }
