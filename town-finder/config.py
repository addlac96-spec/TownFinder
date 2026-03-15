# ─────────────────────────────────────────────────────────────────
#  CONFIGURATION — Finding Our New Home
#  Edit this file to add your API keys and adjust default weights.
# ─────────────────────────────────────────────────────────────────

# ── API Keys ──────────────────────────────────────────────────────
# Walk Score: sign up free at https://www.walkscore.com/professional/api.php
WALKSCORE_API_KEY = ""   # paste your key between the quotes

# U.S. Census Bureau: sign up free at https://api.census.gov/data/key_signup.html
CENSUS_API_KEY = ""      # paste your key between the quotes

# ── Default Scoring Weights (must add up to 100) ──────────────────
# These are the starting values shown in the dashboard sliders.
# The user can adjust them interactively without editing this file.
DEFAULT_WEIGHTS = {
    "safety":       15,   # low crime rate
    "schools":      15,   # school quality
    "weather":      15,   # seasonal match to your preferences
    "healthcare":   10,   # hospital quality & proximity
    "city_access":  10,   # proximity to major city & airport
    "small_town":   10,   # small-town feel (population, density)
    "things_to_do": 10,   # history, attractions, restaurants
    "walkability":   5,   # Walk Score
    "real_estate":   5,   # home/land affordability
    "weekend_trips": 5,   # national parks & destinations within 2 hrs
}

# ── Weather Target Profile ────────────────────────────────────────
# Describes the ideal climate based on your stated preferences.
# Scores are highest for towns that match this profile closely.
WEATHER_TARGET = {
    "summer_high_f":        82,   # ideal avg summer high (June–Aug)
    "winter_low_f":         26,   # ideal avg winter low (Dec–Feb)
    "annual_snowfall_in":   20,   # ideal annual snowfall
    "min_sunshine_hours": 1600,   # minimum acceptable annual sunshine hrs
    "target_sunshine_hrs":2200,   # ideal annual sunshine hours
}

# ── Data Collection Settings ──────────────────────────────────────
# How many years of historical weather data to fetch (1–10)
WEATHER_HISTORY_YEARS = 7

# Max concurrent API requests (higher = faster but more likely to hit rate limits)
MAX_CONCURRENT_REQUESTS = 5

# Seconds to wait between Overpass API requests (be polite to free service)
OVERPASS_DELAY_SECONDS = 1.5

# ── Paths (do not edit) ───────────────────────────────────────────
import os
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT_DIR, "data")
CANDIDATES_FILE = os.path.join(DATA_DIR, "candidates.json")
COLLECTED_DIR = os.path.join(DATA_DIR, "collected")
STATIC_DIR = os.path.join(DATA_DIR, "static")
CMS_HOSPITAL_FILE = os.path.join(STATIC_DIR, "hospitals.csv")
