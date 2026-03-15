"""
Scorer — computes weighted overall scores for each town.

Takes a town dict with collected data and returns a flat scored record
suitable for display in the dashboard.
"""
from __future__ import annotations
from typing import Any


def _clamp(value: float, lo: float = 0, hi: float = 10) -> float:
    return max(lo, min(hi, value))


def _normalize_weights(weights: dict[str, int | float]) -> dict[str, float]:
    """Normalize weights so they sum to 1.0."""
    total = sum(weights.values())
    if total == 0:
        return {k: 1 / len(weights) for k in weights}
    return {k: v / total for k, v in weights.items()}


def score_town(town: dict, weights: dict[str, int | float]) -> dict:
    """
    Compute a weighted overall score for a town from its collected data.

    Args:
        town: Town dict with a "collected" key containing category results.
        weights: Dict mapping category keys to weights (raw numbers, will be normalized).

    Returns:
        Flat dict with all scores and metadata for the dashboard.
    """
    collected = town.get("collected", {})
    norm = _normalize_weights(weights)

    def get_score(category: str, fallback: float = 5.0) -> float:
        cat_data = collected.get(category, {})
        if isinstance(cat_data, dict):
            return _clamp(cat_data.get("score", fallback))
        return _clamp(fallback)

    # Category scores
    safety = get_score("crime")
    schools = get_score("schools")
    weather = get_score("weather")
    healthcare = get_score("healthcare")
    city_access = get_score("airports")
    small_town = get_score("demographics")
    things_to_do = get_score("things_to_do")
    walkability = get_score("walkability")
    real_estate = get_score("real_estate")

    # Weekend destinations: separate score stored on airports result
    airports_raw = collected.get("airports", {})
    if isinstance(airports_raw, dict):
        weekend = airports_raw.get("weekend_score")
        if weekend is None:
            weekend = airports_raw.get("raw", {}).get("weekend_score")
        if weekend is None:
            # Estimate based on region (some regions have more nearby destinations)
            region = town.get("region", "")
            weekend_defaults = {
                "Colorado Front Range": 9.0,
                "Colorado Mountain West": 9.5,
                "Southwest Mountains": 8.5,
                "Pacific Northwest": 8.5,
                "Blue Ridge / Southern Appalachian": 8.0,
                "Shenandoah / Blue Ridge": 7.5,
                "Southwest Virginia / Appalachian": 7.5,
                "New England Foothills": 7.5,
                "Upstate New York": 7.0,
                "Montana / Northern Rockies": 8.5,
                "Idaho / Inland Northwest": 8.0,
                "Great Lakes": 6.5,
                "Ozark Mountains": 6.5,
            }
            weekend = weekend_defaults.get(region, 6.5)
        weekend = _clamp(float(weekend))
    else:
        weekend = 6.5

    scores = {
        "safety": round(safety, 2),
        "schools": round(schools, 2),
        "weather": round(weather, 2),
        "healthcare": round(healthcare, 2),
        "city_access": round(city_access, 2),
        "small_town": round(small_town, 2),
        "things_to_do": round(things_to_do, 2),
        "walkability": round(walkability, 2),
        "real_estate": round(real_estate, 2),
        "weekend_trips": round(weekend, 2),
    }

    # Weighted overall score
    overall = sum(scores[k] * norm.get(k, 0) for k in scores if k in norm)
    overall = _clamp(overall)

    # Build flat output record
    record = {
        "id": town.get("id", ""),
        "name": town.get("name", ""),
        "state": town.get("state", ""),
        "region": town.get("region", ""),
        "population": town.get("population", 0),
        "elevation_ft": town.get("elevation_ft", 0),
        "lat": town.get("lat", 0),
        "lon": town.get("lon", 0),
        "description": town.get("description", ""),
        "culture_tags": town.get("culture_tags", []),
        "metro_name": town.get("metro", {}).get("name", ""),
        "metro_distance_miles": town.get("metro", {}).get("distance_miles", 0),
        "airport_code": town.get("major_airport", {}).get("code", ""),
        "airport_name": town.get("major_airport", {}).get("name", ""),
        "airport_distance_miles": town.get("major_airport", {}).get("distance_miles", 0),
        "median_home_price": (
            collected.get("real_estate", {}).get("raw", {}).get("median_home_value")
            or town.get("static_data", {}).get("median_home_price")
        ),
        # Category scores
        "score_safety": scores["safety"],
        "score_schools": scores["schools"],
        "score_weather": scores["weather"],
        "score_healthcare": scores["healthcare"],
        "score_city_access": scores["city_access"],
        "score_small_town": scores["small_town"],
        "score_things_to_do": scores["things_to_do"],
        "score_walkability": scores["walkability"],
        "score_real_estate": scores["real_estate"],
        "score_weekend_trips": scores["weekend_trips"],
        "overall_score": round(overall, 2),
        # Raw collected data for detail view
        "_collected": collected,
    }

    return record


def rank_towns(towns: list[dict], weights: dict[str, int | float]) -> list[dict]:
    """
    Score and rank all towns by their weighted overall score.

    Args:
        towns: List of town dicts (each with "collected" key).
        weights: Category weights.

    Returns:
        List of scored records sorted by overall_score descending.
    """
    scored = [score_town(t, weights) for t in towns]
    scored.sort(key=lambda x: x["overall_score"], reverse=True)
    for i, record in enumerate(scored):
        record["rank"] = i + 1
    return scored


CATEGORY_LABELS = {
    "safety": "Safety & Crime",
    "schools": "School Quality",
    "weather": "Weather Match",
    "healthcare": "Healthcare",
    "city_access": "City & Airport Access",
    "small_town": "Small Town Feel",
    "things_to_do": "Things to Do / History",
    "walkability": "Walkability",
    "real_estate": "Affordability",
    "weekend_trips": "Weekend Destinations",
}

SCORE_COLUMNS = [f"score_{k}" for k in CATEGORY_LABELS]
