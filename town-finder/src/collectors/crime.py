"""
Crime/safety collector.

Uses pre-researched crime scores embedded in candidates.json (static_data.crime_score).
These are estimates based on FBI UCR 2022 data, AreaVibes crime indices, and public
safety reports, normalized to a 0-10 scale (10 = very safe, 0 = very dangerous).

An optional NeighborhoodScout-style score can be fetched if the town's FBI UCR
city-level data is available. Otherwise, falls back to the bundled estimate.
"""


def _normalize_crime_rate(crimes_per_1k: float) -> float:
    """
    Convert violent + property crime rate per 1,000 residents to a 0-10 safety score.
    National average is ~23.7 per 1,000.
    Very safe communities: <10/1k → score 9-10
    Dangerous:            >50/1k → score 0-3
    """
    if crimes_per_1k <= 5:
        return 10.0
    elif crimes_per_1k <= 10:
        return 9.0 + (10 - crimes_per_1k) / 5 * 1
    elif crimes_per_1k <= 20:
        return 7.0 + (20 - crimes_per_1k) / 10 * 2
    elif crimes_per_1k <= 30:
        return 5.0 + (30 - crimes_per_1k) / 10 * 2
    elif crimes_per_1k <= 50:
        return 3.0 + (50 - crimes_per_1k) / 20 * 2
    else:
        return max(0, 3.0 - (crimes_per_1k - 50) / 50 * 3)


def collect(town: dict) -> dict:
    """
    Return safety/crime score for a town.

    Args:
        town: Town dict from candidates.json

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    static = town.get("static_data", {})
    score = static.get("crime_score")

    if score is not None:
        return {
            "score": float(score),
            "raw": {
                "score": float(score),
                "scale": "0 (dangerous) to 10 (very safe)",
                "note": "Based on FBI UCR 2022 data and public safety indices",
            },
            "source": "FBI UCR 2022 / AreaVibes (pre-processed)",
            "error": None,
        }

    # Fallback: estimate from population and region
    pop = town.get("population", 5000)
    region = town.get("region", "")

    # Small towns in scenic mountain areas tend to be safer
    if pop < 3000:
        base = 8.0
    elif pop < 10000:
        base = 7.5
    elif pop < 30000:
        base = 7.0
    else:
        base = 6.5

    return {
        "score": round(base, 1),
        "raw": {"estimated": True, "population": pop},
        "source": "Estimated (population-based proxy)",
        "error": "No pre-populated crime data; using population proxy",
    }
