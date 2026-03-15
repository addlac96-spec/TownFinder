from __future__ import annotations

"""
Weather collector — uses Open-Meteo archive API (free, no key required).
Fetches historical daily data and computes climate statistics for each town,
then scores against the user's ideal weather profile.
"""
import requests
import math
from datetime import date, timedelta


def _fetch_climate(lat: float, lon: float, years: int = 7) -> dict | None:
    end = date.today().replace(month=1, day=1) - timedelta(days=1)
    start = end.replace(year=end.year - years, month=1, day=1)

    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,sunshine_duration",
        "temperature_unit": "fahrenheit",
        "precipitation_unit": "inch",
        "timezone": "auto",
    }
    try:
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return None


def _compute_stats(data: dict) -> dict:
    daily = data.get("daily", {})
    tmax = daily.get("temperature_2m_max", [])
    tmin = daily.get("temperature_2m_min", [])
    snow = daily.get("snowfall_sum", [])       # cm — will convert
    sun = daily.get("sunshine_duration", [])   # seconds/day
    time = daily.get("time", [])

    if not tmax:
        return {}

    def month_vals(values, months):
        result = []
        for i, t in enumerate(time):
            m = int(t[5:7])
            if m in months and i < len(values) and values[i] is not None:
                result.append(values[i])
        return result

    summer_highs = month_vals(tmax, {6, 7, 8})
    winter_lows = month_vals(tmin, {12, 1, 2})
    fall_highs = month_vals(tmax, {9, 10, 11})
    fall_lows = month_vals(tmin, {9, 10, 11})

    # Snowfall: convert cm → inches, then sum per year
    snow_in = [s * 0.393701 for s in snow if s is not None]
    total_snow = sum(snow_in)
    years_of_data = max(1, len(time) / 365.25)
    annual_snow = total_snow / years_of_data

    # Sunshine: seconds → annual hours
    total_sun_sec = sum(s for s in sun if s is not None)
    annual_sun_hrs = (total_sun_sec / years_of_data) / 3600

    # Precipitation days
    precip = daily.get("precipitation_sum", [])
    precip_days = sum(1 for p in precip if p is not None and p > 0.04)
    annual_precip_days = precip_days / years_of_data

    # Fall temperature swing (difference between avg high and low in fall — bigger = more dramatic)
    fall_swing = (sum(fall_highs) / max(1, len(fall_highs))) - (
        sum(fall_lows) / max(1, len(fall_lows))
    )

    # Monthly temperature profile (for dashboard chart — appears after re-collection)
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly_avg_high_f = {}
    monthly_avg_low_f = {}
    for m_num, m_name in enumerate(month_names, 1):
        m_highs = month_vals(tmax, {m_num})
        m_lows = month_vals(tmin, {m_num})
        monthly_avg_high_f[m_name] = round(sum(m_highs) / max(1, len(m_highs)), 1) if m_highs else None
        monthly_avg_low_f[m_name] = round(sum(m_lows) / max(1, len(m_lows)), 1) if m_lows else None

    return {
        "avg_summer_high_f": round(sum(summer_highs) / max(1, len(summer_highs)), 1),
        "avg_winter_low_f": round(sum(winter_lows) / max(1, len(winter_lows)), 1),
        "annual_snowfall_inches": round(annual_snow, 1),
        "annual_sunshine_hours": round(annual_sun_hrs),
        "annual_precip_days": round(annual_precip_days),
        "fall_temp_swing_f": round(fall_swing, 1),
        "monthly_avg_high_f": monthly_avg_high_f,
        "monthly_avg_low_f": monthly_avg_low_f,
    }


def _score_weather(stats: dict, target: dict) -> float:
    """Score 0-10 how well the town's climate matches the user's preferences."""
    if not stats:
        return 5.0  # neutral default

    summer_high = stats.get("avg_summer_high_f", 80)
    winter_low = stats.get("avg_winter_low_f", 25)
    snowfall = stats.get("annual_snowfall_inches", 15)
    sunshine = stats.get("annual_sunshine_hours", 1800)
    fall_swing = stats.get("fall_temp_swing_f", 30)

    # ── Summer comfort (target: 78-88°F) ──────────────────────────
    tgt_s = target.get("summer_high_f", 82)
    if summer_high < 65:
        s_score = max(0, (summer_high - 50) / 15 * 4)
    elif summer_high <= 90:
        s_score = 10 - abs(summer_high - tgt_s) / 8 * 3
    else:
        s_score = max(0, 10 - (summer_high - 90) / 8 * 10)

    # ── Winter character (target: 20-35°F, light frost/snow) ──────
    tgt_w = target.get("winter_low_f", 26)
    if winter_low > 50:
        w_score = 1.0  # too mild, no winter character
    elif winter_low > 40:
        w_score = max(2, 4 - (winter_low - 40) / 10 * 2)
    elif winter_low >= 18:
        w_score = 10 - abs(winter_low - tgt_w) / 10 * 3
    elif winter_low >= 5:
        w_score = max(4, 8 - (18 - winter_low) / 13 * 4)
    else:
        w_score = max(0, 4 - abs(winter_low - 5) / 15 * 4)

    # ── Snowfall (target: 10-40 inches) ───────────────────────────
    tgt_snow = target.get("annual_snowfall_in", 20)
    if snowfall < 3:
        snow_score = 1.5
    elif snowfall < 10:
        snow_score = 1.5 + (snowfall - 3) / 7 * 5
    elif snowfall <= 50:
        snow_score = 10 - abs(snowfall - tgt_snow) / 20 * 3
    elif snowfall <= 90:
        snow_score = max(3, 8 - (snowfall - 50) / 40 * 5)
    else:
        snow_score = max(0, 3 - (snowfall - 90) / 50 * 3)

    # ── Sunshine (higher is better, user is from sunny CA) ────────
    tgt_sun_min = target.get("min_sunshine_hours", 1600)
    tgt_sun = target.get("target_sunshine_hrs", 2200)
    if sunshine >= tgt_sun:
        sun_score = 10.0
    elif sunshine >= tgt_sun_min:
        sun_score = 6 + (sunshine - tgt_sun_min) / (tgt_sun - tgt_sun_min) * 4
    elif sunshine >= 1000:
        sun_score = max(2, 6 * (sunshine - 1000) / (tgt_sun_min - 1000))
    else:
        sun_score = 0

    # ── Fall foliage potential (bigger temp swing = more dramatic fall) ──
    if fall_swing >= 40:
        fall_score = 10.0
    elif fall_swing >= 25:
        fall_score = 6 + (fall_swing - 25) / 15 * 4
    elif fall_swing >= 15:
        fall_score = 3 + (fall_swing - 15) / 10 * 3
    else:
        fall_score = fall_swing / 15 * 3

    scores = {
        "summer": max(0, min(10, s_score)),
        "winter": max(0, min(10, w_score)),
        "snow": max(0, min(10, snow_score)),
        "sunshine": max(0, min(10, sun_score)),
        "fall_foliage": max(0, min(10, fall_score)),
    }

    weights = {"summer": 0.25, "winter": 0.30, "snow": 0.20, "sunshine": 0.15, "fall_foliage": 0.10}
    overall = sum(scores[k] * weights[k] for k in scores)
    return round(max(0, min(10, overall)), 2)


def collect(town: dict, target: dict = None) -> dict:
    """
    Collect weather data for a town and return a standardized result dict.

    Args:
        town: Town dict from candidates.json
        target: Weather target profile dict from config.py (WEATHER_TARGET)

    Returns:
        {"score": float, "raw": dict, "source": str, "error": str|None}
    """
    if target is None:
        from config import WEATHER_TARGET
        target = WEATHER_TARGET

    lat = town["lat"]
    lon = town["lon"]

    data = _fetch_climate(lat, lon)
    if data is None:
        return {
            "score": 5.0,
            "raw": {},
            "source": "Open-Meteo (failed)",
            "error": "Could not fetch weather data",
        }

    stats = _compute_stats(data)
    score = _score_weather(stats, target)

    return {
        "score": score,
        "raw": stats,
        "source": "Open-Meteo Archive API (historical)",
        "error": None,
    }
