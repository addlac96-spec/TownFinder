"""
Things-to-do collector — uses OpenStreetMap Overpass API (free, no key required).
Counts tourism, historic, leisure, and amenity POIs within configurable radii.
"""
import time
import requests
import math

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def _overpass_query(lat: float, lon: float, radius_m: int, tag_filter: str) -> list:
    """Run an Overpass QL query and return list of elements."""
    query = f"""
[out:json][timeout:30];
(
  node[{tag_filter}](around:{radius_m},{lat},{lon});
  way[{tag_filter}](around:{radius_m},{lat},{lon});
);
out count;
"""
    try:
        r = requests.post(OVERPASS_URL, data={"data": query}, timeout=35)
        r.raise_for_status()
        data = r.json()
        return data.get("elements", [])
    except Exception:
        return []


def _count_overpass(lat: float, lon: float, radius_m: int, tag_filter: str) -> int:
    """Return element count for a given tag filter within radius."""
    query = f"""
[out:json][timeout:30];
(
  node[{tag_filter}](around:{radius_m},{lat},{lon});
  way[{tag_filter}](around:{radius_m},{lat},{lon});
);
out count;
"""
    try:
        r = requests.post(OVERPASS_URL, data={"data": query}, timeout=35)
        r.raise_for_status()
        data = r.json()
        elements = data.get("elements", [])
        # Overpass "out count" returns one element with tags.total
        if elements and "tags" in elements[0]:
            return int(elements[0]["tags"].get("total", 0))
        return len(elements)
    except Exception:
        return 0


def collect(town: dict, delay_seconds: float = 1.5) -> dict:
    """
    Collect things-to-do data for a town via OpenStreetMap Overpass API.

    Counts:
    - Historic POIs within 30 miles (NRHP-type sites, old buildings, battlefields)
    - Tourism attractions within 30 miles
    - Restaurants & cafes within 5 miles of town center
    - Parks & recreation within 30 miles
    - Walkable downtown amenities within 1 mile

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    lat = town["lat"]
    lon = town["lon"]

    r_downtown_m = 1600     # 1 mile — walkable core
    r_local_m = 8000        # 5 miles — local amenities
    r_regional_m = 48000    # 30 miles — day-trip attractions

    counts = {}
    errors = []

    queries = [
        ("historic_sites", r_regional_m, '"historic"~"monument|memorial|ruins|fort|battlefield|building|archaeological_site"'),
        ("tourism_attractions", r_regional_m, '"tourism"~"museum|attraction|artwork|gallery|viewpoint|theme_park|zoo"'),
        ("parks_nature", r_regional_m, '"leisure"~"park|nature_reserve|garden"'),
        ("restaurants", r_local_m, '"amenity"~"restaurant|cafe|pub|fast_food"'),
        ("downtown_amenities", r_downtown_m, '"amenity"~"restaurant|cafe|bar|pub|marketplace|library|community_centre"'),
        ("natural_features", r_regional_m, '"natural"~"peak|volcano|hot_spring|waterfall"'),
        ("sports_recreation", r_regional_m, '"leisure"~"sports_centre|stadium|pitch|golf_course|ski_resort"'),
    ]

    for key, radius, tag in queries:
        n = _count_overpass(lat, lon, radius, tag)
        counts[key] = n
        time.sleep(delay_seconds)

    raw = counts.copy()

    # ── Scoring ──────────────────────────────────────────────────────
    # Weights: history matters most (user loves history), then tourism/nature
    scores = {}

    def score_count(n: int, thresholds: list[tuple[int, float]]) -> float:
        """Map count to 0-10 using threshold breakpoints [(count, score), ...]."""
        for i in range(len(thresholds) - 1, -1, -1):
            if n >= thresholds[i][0]:
                return thresholds[i][1]
        return 0.0

    scores["historic"] = score_count(
        counts.get("historic_sites", 0),
        [(0, 1), (3, 3), (8, 5), (15, 7), (25, 8.5), (40, 10)],
    )
    scores["tourism"] = score_count(
        counts.get("tourism_attractions", 0),
        [(0, 1), (3, 3), (8, 5), (15, 7), (25, 8.5), (40, 10)],
    )
    scores["parks"] = score_count(
        counts.get("parks_nature", 0),
        [(0, 2), (2, 4), (5, 6), (10, 7.5), (20, 9), (35, 10)],
    )
    scores["restaurants"] = score_count(
        counts.get("restaurants", 0),
        [(0, 0), (5, 3), (15, 5), (30, 6.5), (50, 8), (100, 10)],
    )
    scores["downtown"] = score_count(
        counts.get("downtown_amenities", 0),
        [(0, 0), (3, 3), (8, 5), (15, 7), (25, 8.5), (40, 10)],
    )
    scores["natural"] = score_count(
        counts.get("natural_features", 0),
        [(0, 2), (1, 5), (3, 7), (6, 8.5), (10, 10)],
    )

    weights = {
        "historic": 0.25,
        "tourism": 0.20,
        "parks": 0.20,
        "restaurants": 0.15,
        "downtown": 0.10,
        "natural": 0.10,
    }
    overall = sum(scores[k] * weights[k] for k in weights)
    overall = round(max(0, min(10, overall)), 2)

    raw["component_scores"] = {k: round(v, 2) for k, v in scores.items()}

    return {
        "score": overall,
        "raw": raw,
        "source": "OpenStreetMap Overpass API",
        "error": None if not errors else "; ".join(errors),
    }
