from __future__ import annotations

"""
Demographics collector — computes small-town feel score from population and density.

Uses population data embedded in candidates.json.
Optionally enhances with US Census Bureau API data (free, requires API key).
"""
import requests


def _fetch_census_data(state: str, city_name: str, api_key: str) -> dict | None:
    """
    Fetch population and housing data from Census Bureau ACS 5-year estimates.
    Returns dict with population, housing_units, or None on failure.
    """
    if not api_key:
        return None

    state_fips = {
        "VA": "51", "WV": "54", "NC": "37", "TN": "47", "VT": "50",
        "MA": "25", "NH": "33", "NY": "36", "CO": "08", "AZ": "04",
        "NM": "35", "WA": "53", "OR": "41", "MT": "30", "ID": "16",
        "MI": "26", "WI": "55", "IL": "17", "AR": "05",
    }.get(state)

    if not state_fips:
        return None

    try:
        url = "https://api.census.gov/data/2022/acs/acs5"
        params = {
            "get": "NAME,B01003_001E,B25001_001E",  # total pop, housing units
            "for": "place:*",
            "in": f"state:{state_fips}",
            "key": api_key,
        }
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()

        # data[0] is header row
        headers = data[0]
        name_idx = headers.index("NAME")
        pop_idx = headers.index("B01003_001E")
        hu_idx = headers.index("B25001_001E")

        city_lower = city_name.lower()
        for row in data[1:]:
            row_name = row[name_idx].lower()
            if city_lower in row_name:
                return {
                    "population": int(row[pop_idx]) if row[pop_idx] else None,
                    "housing_units": int(row[hu_idx]) if row[hu_idx] else None,
                }
        return None
    except Exception:
        return None


def _score_small_town_feel(population: int) -> float:
    """
    Score how much the town has a small-town feel based on population.
    User wants small-town feel: 2,000-25,000 is ideal.
    Very small (<2k) may lack amenities; very large (>60k) loses small-town character.
    """
    if population <= 0:
        return 5.0
    elif population < 1000:
        return 6.0  # genuinely tiny — charming but may lack services
    elif population < 3000:
        return 8.0
    elif population < 10000:
        return 10.0  # ideal sweet spot
    elif population < 20000:
        return 9.0
    elif population < 35000:
        return 7.5
    elif population < 55000:
        return 6.0
    elif population < 80000:
        return 4.0
    else:
        return 2.0


def collect(town: dict, api_key: str = "") -> dict:
    """
    Collect demographics / small-town feel data for a town.

    Args:
        town: Town dict from candidates.json
        api_key: Census Bureau API key (optional)

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    if not api_key:
        try:
            from config import CENSUS_API_KEY
            api_key = CENSUS_API_KEY
        except ImportError:
            api_key = ""

    population = town.get("population", 5000)
    elevation = town.get("elevation_ft", 0)
    region = town.get("region", "")

    # Try to enhance with live Census data
    census = None
    if api_key:
        try:
            census = _fetch_census_data(town["state"], town["name"], api_key)
            if census and census.get("population"):
                population = census["population"]
        except Exception:
            pass

    score = _score_small_town_feel(population)

    # Bonus: elevation bonus for mountain towns (user wants near mountains)
    if elevation >= 4000:
        score = min(10, score + 0.5)
    elif elevation >= 2000:
        score = min(10, score + 0.3)
    elif elevation >= 1000:
        score = min(10, score + 0.1)

    raw = {
        "population": population,
        "elevation_ft": elevation,
        "region": region,
        "census_enhanced": census is not None,
    }
    if census:
        raw["housing_units"] = census.get("housing_units")

    return {
        "score": round(score, 2),
        "raw": raw,
        "source": "candidates.json" + (" + Census ACS 5yr" if census else ""),
        "error": None,
    }
