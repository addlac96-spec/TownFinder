from __future__ import annotations

"""
Walkability collector — key-free multi-ring OSM Overpass system.

Fetches all walkable amenities within 1,600m (20-min walk) of the town center
in a single query, then bins them by distance ring and category in Python.

Three rings:
  • Ring 1 — ≤400m (5-min walk):  daily needs (grocery, pharmacy, cafe, bakery)
  • Ring 2 — ≤800m (10-min walk): dining + services (restaurant, bar, bank, library)
  • Ring 3 — ≤1,600m (20-min walk): recreation + transit (park, gym, bus stop)

No API key required.
"""
import math
import time
import requests


# ── Category classifiers ─────────────────────────────────────────────────────

_DAILY_NEEDS_AMENITY = {
    "cafe", "bakery", "pharmacy", "convenience", "supermarket", "marketplace",
    "fast_food", "deli",
}
_DAILY_NEEDS_SHOP = {
    "convenience", "bakery", "butcher", "greengrocer", "supermarket",
    "grocery", "deli", "farm", "seafood",
}

_DINING_AMENITY = {"restaurant", "bar", "pub", "biergarten", "food_court", "ice_cream"}
_DINING_SHOP = {"deli", "chocolate", "confectionery", "pastry"}

_SERVICES_AMENITY = {
    "bank", "atm", "library", "post_office", "post_box", "social_facility",
    "community_centre", "townhall", "cinema", "theatre",
}

_RECREATION_LEISURE = {
    "park", "sports_centre", "fitness_centre", "swimming_pool", "playground",
    "garden", "nature_reserve", "stadium", "track",
}
_RECREATION_AMENITY = {"parking", "bicycle_parking", "bicycle_rental"}  # minor

_TRANSIT_HW = {"bus_stop"}
_TRANSIT_RAILWAY = {"station", "halt", "tram_stop", "subway_entrance"}
_TRANSIT_AMENITY = {"bus_station", "ferry_terminal", "taxi"}


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371000  # metres
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _classify(tags: dict) -> str | None:
    """Return category string or None if not relevant."""
    amenity = tags.get("amenity", "")
    shop = tags.get("shop", "")
    leisure = tags.get("leisure", "")
    highway = tags.get("highway", "")
    railway = tags.get("railway", "")

    if amenity in _DAILY_NEEDS_AMENITY or shop in _DAILY_NEEDS_SHOP:
        return "daily_needs"
    if amenity in _DINING_AMENITY or shop in _DINING_SHOP:
        return "dining"
    if amenity in _SERVICES_AMENITY:
        return "services"
    if leisure in _RECREATION_LEISURE:
        return "recreation"
    if highway in _TRANSIT_HW or railway in _TRANSIT_RAILWAY or amenity in _TRANSIT_AMENITY:
        return "transit"
    return None


def _score_category(count: int, thresholds: tuple) -> float:
    """Map count to 0-10 using linear interpolation between threshold steps."""
    # thresholds: list of (count, score) pairs
    t = thresholds
    if count <= 0:
        return t[0][1]
    for i in range(len(t) - 1):
        lo_c, lo_s = t[i]
        hi_c, hi_s = t[i + 1]
        if lo_c <= count <= hi_c:
            frac = (count - lo_c) / max(1, hi_c - lo_c)
            return lo_s + frac * (hi_s - lo_s)
    return t[-1][1]


# (count, score) thresholds per category
_THRESHOLDS = {
    "daily_needs": ((0, 0.0), (2, 5.0), (5, 7.0), (10, 9.0), (18, 10.0)),
    "dining":      ((0, 0.0), (5, 5.0), (15, 7.0), (30, 9.0), (50, 10.0)),
    "services":    ((0, 1.0), (1, 4.0), (3, 7.0),  (6, 9.0),  (10, 10.0)),
    "recreation":  ((0, 1.0), (2, 5.0), (5, 7.5),  (10, 9.0), (20, 10.0)),
    "transit":     ((0, 1.0), (1, 4.0), (3, 7.0),  (5, 9.0),  (8, 10.0)),
}

_WEIGHTS = {
    "daily_needs": 0.35,
    "dining":      0.25,
    "services":    0.20,
    "recreation":  0.15,
    "transit":     0.05,
}

_RING_LABELS = {
    400:  "5_min_walk",
    800:  "10_min_walk",
    1600: "20_min_walk",
}


def _fetch_osm_amenities(lat: float, lon: float, delay: float = 1.0) -> list[dict]:
    """Single Overpass query — all relevant nodes within 1,600m."""
    url = "https://overpass-api.de/api/interpreter"
    query = f"""
[out:json][timeout:30];
(
  node["amenity"~"restaurant|cafe|bar|pub|fast_food|bakery|pharmacy|bank|library|post_office|bus_station|community_centre|cinema|theatre|townhall|marketplace|convenience|supermarket|ferry_terminal|taxi|bicycle_rental|social_facility"](around:1600,{lat},{lon});
  node["shop"~"convenience|bakery|butcher|greengrocer|supermarket|grocery|deli|farm|seafood|chocolate|confectionery|pastry"](around:1600,{lat},{lon});
  node["leisure"~"park|sports_centre|fitness_centre|swimming_pool|playground|garden|nature_reserve|stadium|track"](around:1600,{lat},{lon});
  node["highway"="bus_stop"](around:1600,{lat},{lon});
  node["railway"~"station|halt|tram_stop|subway_entrance"](around:1600,{lat},{lon});
  way["leisure"~"park|garden|nature_reserve|sports_centre"](around:1600,{lat},{lon});
);
out center;
"""
    time.sleep(delay)
    r = requests.post(url, data={"data": query}, timeout=35)
    r.raise_for_status()
    return r.json().get("elements", [])


def _compute_walkability(lat: float, lon: float, delay: float = 1.0) -> dict:
    """
    Fetch OSM nodes within 1,600m and return per-ring per-category counts + score.
    Falls back gracefully on error.
    """
    try:
        elements = _fetch_osm_amenities(lat, lon, delay)
    except Exception:
        return {
            "score": 5.0,
            "raw": {"error": "OSM query failed"},
            "source": "OSM Overpass",
            "error": "OSM query failed; using default score",
        }

    # Bin into rings and categories
    rings: dict[int, dict[str, int]] = {
        400:  {"daily_needs": 0, "dining": 0, "services": 0, "recreation": 0, "transit": 0},
        800:  {"daily_needs": 0, "dining": 0, "services": 0, "recreation": 0, "transit": 0},
        1600: {"daily_needs": 0, "dining": 0, "services": 0, "recreation": 0, "transit": 0},
    }

    for el in elements:
        tags = el.get("tags", {})
        category = _classify(tags)
        if not category:
            continue
        # Get coordinates (nodes have lat/lon; ways have center)
        if el["type"] == "way":
            center = el.get("center", {})
            el_lat = center.get("lat")
            el_lon = center.get("lon")
        else:
            el_lat = el.get("lat")
            el_lon = el.get("lon")
        if el_lat is None or el_lon is None:
            continue
        dist = _haversine(lat, lon, el_lat, el_lon)
        for ring in (400, 800, 1600):
            if dist <= ring:
                rings[ring][category] += 1
                break

    # Cumulative counts per category (e.g. 800m includes 400m items)
    cum: dict[str, int] = {"daily_needs": 0, "dining": 0, "services": 0, "recreation": 0, "transit": 0}
    for ring in (400, 800, 1600):
        for cat in cum:
            cum[cat] += rings[ring][cat]

    # Score: primary ring for each category
    cat_scores = {}
    cat_scores["daily_needs"] = _score_category(
        rings[400]["daily_needs"] + rings[800]["daily_needs"],  # 5+10 min
        _THRESHOLDS["daily_needs"],
    )
    cat_scores["dining"] = _score_category(
        rings[400]["dining"] + rings[800]["dining"],
        _THRESHOLDS["dining"],
    )
    cat_scores["services"] = _score_category(
        rings[400]["services"] + rings[800]["services"],
        _THRESHOLDS["services"],
    )
    cat_scores["recreation"] = _score_category(
        cum["recreation"],
        _THRESHOLDS["recreation"],
    )
    cat_scores["transit"] = _score_category(
        cum["transit"],
        _THRESHOLDS["transit"],
    )

    overall = sum(cat_scores[c] * _WEIGHTS[c] for c in cat_scores)

    return {
        "score": round(overall, 2),
        "raw": {
            # Per-ring cumulative counts
            "within_5min_walk": {c: rings[400][c] for c in rings[400]},
            "within_10min_walk": {c: rings[400][c] + rings[800][c] for c in rings[800]},
            "within_20min_walk": {c: cum[c] for c in cum},
            # Category sub-scores
            "category_scores": {c: round(cat_scores[c], 1) for c in cat_scores},
            "total_nodes_found": len(elements),
        },
        "source": "OpenStreetMap Overpass API (multi-ring)",
        "error": None,
    }


def collect(town: dict, api_key: str = "") -> dict:
    """
    Collect walkability data for a town using OSM Overpass.

    Args:
        town: Town dict from candidates.json
        api_key: Not used (kept for API compatibility)

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    lat = town["lat"]
    lon = town["lon"]
    return _compute_walkability(lat, lon)
