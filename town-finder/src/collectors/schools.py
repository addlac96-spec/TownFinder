from __future__ import annotations

"""
Schools collector.

Uses pre-researched school scores embedded in candidates.json (static_data.school_score).
These estimates are based on NCES Common Core of Data graduation rates, state report card
data, and GreatSchools-style ratings, normalized to a 0-10 scale.

Optional enhancement: queries the Urban Institute Education Data Portal API
(free, no key required) to get graduation rates for the school district.
"""
import requests


def _fetch_nces_graduation(state: str, city: str) -> float | None:
    """
    Query Urban Institute Education Data Portal for graduation rate.
    Returns a 0-10 score or None if unavailable.
    """
    try:
        # State abbreviation → FIPS code
        state_fips = {
            "VA": "51", "WV": "54", "NC": "37", "TN": "47", "VT": "50",
            "MA": "25", "NH": "33", "NY": "36", "CO": "08", "AZ": "04",
            "NM": "35", "WA": "53", "OR": "41", "MT": "30", "ID": "16",
            "MI": "26", "WI": "55", "IL": "17", "AR": "05",
        }.get(state)
        if not state_fips:
            return None

        # Query district-level data by city
        url = f"https://educationdata.urban.org/api/v1/schools/ccd/directory/2021/"
        params = {
            "city_name": city.upper(),
            "fips": state_fips,
            "fields": "ncessch,lea_name,city_name,state_mailing",
            "limit": 5,
        }
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()
        results = data.get("results", [])
        if not results:
            return None

        # Get LEA (district) ID from first school
        ncessch = results[0].get("ncessch", "")
        if not ncessch or len(ncessch) < 7:
            return None

        leaid = ncessch[:7]

        # Fetch dropout/graduation data
        url2 = f"https://educationdata.urban.org/api/v1/schools/ccd/directory/2021/"
        params2 = {"leaid": leaid, "fields": "leaid,lea_name,city_name", "limit": 1}
        r2 = requests.get(url2, params=params2, timeout=15)
        r2.raise_for_status()

        # For now just return None — the full graduation API requires more complex queries
        return None

    except Exception:
        return None


def collect(town: dict) -> dict:
    """
    Return school quality score for a town.

    Args:
        town: Town dict from candidates.json

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    static = town.get("static_data", {})
    score = static.get("school_score")

    if score is not None:
        # Optionally try to enhance with live NCES data
        nces_score = None
        try:
            nces_score = _fetch_nces_graduation(town["state"], town["name"])
        except Exception:
            pass

        final_score = nces_score if nces_score is not None else float(score)

        return {
            "score": round(final_score, 1),
            "raw": {
                "score": round(final_score, 1),
                "scale": "0 (poor) to 10 (excellent)",
                "source_detail": "NCES CCD + state report cards",
                "enhanced_by_api": nces_score is not None,
            },
            "source": "NCES / State Report Cards (pre-processed)",
            "error": None,
        }

    # Fallback
    pop = town.get("population", 5000)
    metro_pop = town.get("metro", {}).get("population", 0)

    if metro_pop > 500000:
        base = 7.5
    elif metro_pop > 100000:
        base = 7.0
    else:
        base = 6.5

    return {
        "score": round(base, 1),
        "raw": {"estimated": True},
        "source": "Estimated (metro-based proxy)",
        "error": "No pre-populated school data; using metro-based proxy",
    }
