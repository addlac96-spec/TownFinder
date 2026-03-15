from __future__ import annotations

"""
Real estate collector.

Uses Zillow Research public CSV data (ZHVI — Zillow Home Value Index by city).
Falls back to pre-populated median_home_price from candidates.json static_data.

Scores affordability: lower median price = higher score (user wants land + home
for under-budget, not a luxury purchase).
"""
import os
import requests
import csv
import io


ZHVI_URL = (
    "https://files.zillowstatic.com/research/public_csvs/zhvi/"
    "City_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv"
)

_ZHVI_CACHE: dict[str, float] | None = None


def _load_zhvi() -> dict[str, float]:
    """Download Zillow ZHVI CSV and parse it. Returns {city_state_key: price}."""
    global _ZHVI_CACHE
    if _ZHVI_CACHE is not None:
        return _ZHVI_CACHE

    # Check for local cached copy
    cache_path = None
    try:
        from config import STATIC_DIR
        cache_path = os.path.join(STATIC_DIR, "zhvi.csv")
    except ImportError:
        pass

    if cache_path and os.path.exists(cache_path):
        try:
            with open(cache_path, newline="", encoding="utf-8") as f:
                _ZHVI_CACHE = _parse_zhvi_csv(f.read())
            if _ZHVI_CACHE:
                return _ZHVI_CACHE
        except Exception:
            pass

    # Download from Zillow
    try:
        r = requests.get(ZHVI_URL, timeout=30)
        r.raise_for_status()
        content = r.text

        if cache_path:
            try:
                os.makedirs(os.path.dirname(cache_path), exist_ok=True)
                with open(cache_path, "w", encoding="utf-8") as f:
                    f.write(content)
            except Exception:
                pass

        _ZHVI_CACHE = _parse_zhvi_csv(content)
        return _ZHVI_CACHE
    except Exception:
        _ZHVI_CACHE = {}
        return _ZHVI_CACHE


def _parse_zhvi_csv(content: str) -> dict[str, float]:
    """Parse ZHVI CSV and return the latest value per city."""
    result = {}
    try:
        reader = csv.DictReader(io.StringIO(content))
        headers = reader.fieldnames or []
        # Latest column is the last date column (rightmost)
        date_cols = [h for h in headers if len(h) == 10 and h[4] == "-" and h[7] == "-"]
        if not date_cols:
            return result
        latest_col = sorted(date_cols)[-1]

        for row in reader:
            city = row.get("RegionName", "").strip()
            state_id = row.get("StateCodeFIPS", "") or row.get("StateName", "")
            state_name = row.get("StateName", "").strip()
            # Try to get state abbreviation
            state_abbr = row.get("State", "").strip()
            if not state_abbr:
                # Convert state name to abbreviation
                abbr_map = {
                    "Virginia": "VA", "West Virginia": "WV", "North Carolina": "NC",
                    "Tennessee": "TN", "Vermont": "VT", "Massachusetts": "MA",
                    "New Hampshire": "NH", "New York": "NY", "Colorado": "CO",
                    "Arizona": "AZ", "New Mexico": "NM", "Washington": "WA",
                    "Oregon": "OR", "Montana": "MT", "Idaho": "ID",
                    "Michigan": "MI", "Wisconsin": "WI", "Illinois": "IL",
                    "Arkansas": "AR",
                }
                state_abbr = abbr_map.get(state_name, "")

            val = row.get(latest_col, "")
            if val and val.strip():
                try:
                    price = float(val.strip())
                    key = f"{city.lower()}_{state_abbr.lower()}"
                    result[key] = price
                except ValueError:
                    pass
    except Exception:
        pass
    return result


def _score_affordability(median_price: float) -> float:
    """
    Score land/home affordability. Lower price → higher score.
    User wants land + house (< 1 acre), so under $350k is attractive.
    """
    if median_price <= 150000:
        return 10.0
    elif median_price <= 250000:
        return 9.0 - (median_price - 150000) / 100000 * 1
    elif median_price <= 350000:
        return 8.0 - (median_price - 250000) / 100000 * 2
    elif median_price <= 500000:
        return 6.0 - (median_price - 350000) / 150000 * 2
    elif median_price <= 700000:
        return 4.0 - (median_price - 500000) / 200000 * 2
    elif median_price <= 1000000:
        return 2.0 - (median_price - 700000) / 300000 * 1
    else:
        return max(0, 1.0 - (median_price - 1000000) / 1000000)


def collect(town: dict) -> dict:
    """
    Collect real estate affordability data for a town.

    Args:
        town: Town dict from candidates.json

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    name = town["name"].strip()
    state = town["state"].strip()

    # Try Zillow ZHVI
    zhvi = _load_zhvi()
    key = f"{name.lower()}_{state.lower()}"
    zillow_price = zhvi.get(key)

    # Also try with common name variations
    if zillow_price is None:
        for variant in [name.lower().replace(" ", ""), name.lower()]:
            key2 = f"{variant}_{state.lower()}"
            if key2 in zhvi:
                zillow_price = zhvi[key2]
                break

    if zillow_price:
        score = _score_affordability(zillow_price)
        return {
            "score": round(score, 2),
            "raw": {
                "median_home_value": round(zillow_price),
                "source": "Zillow ZHVI",
            },
            "source": "Zillow Research (ZHVI)",
            "error": None,
        }

    # Fallback: use pre-populated price from candidates.json
    static = town.get("static_data", {})
    static_price = static.get("median_home_price")
    static_score = static.get("real_estate_score")

    if static_score is not None:
        return {
            "score": float(static_score),
            "raw": {
                "median_home_value": static_price,
                "estimated": True,
            },
            "source": "Pre-researched estimate (Zillow / Realtor.com)",
            "error": "Zillow CSV not available; using bundled estimate",
        }

    return {
        "score": 6.0,
        "raw": {"estimated": True},
        "source": "Estimated",
        "error": "No real estate data available",
    }
