"""
Data Manager — orchestrates data collection, caching, and loading.

Workflow:
1. Load candidate towns from data/candidates.json
2. For each town, check if data/collected/{id}.json exists
3. If yes, load from cache; if no, run all collectors
4. Save results to cache

Designed to run from Streamlit with a progress bar callback.
"""
from __future__ import annotations
import json
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable

# Add project root to path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _load_json(path: str) -> dict | list | None:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _save_json(path: str, data: dict | list) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _collect_town(town: dict, config: dict) -> dict:
    """Run all collectors for a single town. Returns town dict with 'collected' key."""
    from src.collectors import weather, airports, crime, schools, healthcare, real_estate, demographics, things_to_do, walkability

    collected = {}
    errors = []

    # ── Fast/static collectors (no network) ──────────────────────
    try:
        collected["crime"] = crime.collect(town)
    except Exception as e:
        collected["crime"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    try:
        collected["schools"] = schools.collect(town)
    except Exception as e:
        collected["schools"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    try:
        collected["airports"] = airports.collect(town, fetch_weekend=True)
    except Exception as e:
        collected["airports"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    try:
        collected["demographics"] = demographics.collect(
            town, api_key=config.get("census_api_key", "")
        )
    except Exception as e:
        collected["demographics"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    # ── Network collectors ────────────────────────────────────────
    try:
        collected["weather"] = weather.collect(
            town, target=config.get("weather_target")
        )
    except Exception as e:
        collected["weather"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    try:
        collected["healthcare"] = healthcare.collect(town)
    except Exception as e:
        collected["healthcare"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    try:
        collected["real_estate"] = real_estate.collect(town)
    except Exception as e:
        collected["real_estate"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    try:
        collected["walkability"] = walkability.collect(
            town, api_key=config.get("walkscore_api_key", "")
        )
    except Exception as e:
        collected["walkability"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    # Things to do last (slowest due to Overpass rate limiting)
    try:
        collected["things_to_do"] = things_to_do.collect(
            town, delay_seconds=config.get("overpass_delay", 1.5)
        )
    except Exception as e:
        collected["things_to_do"] = {"score": 5.0, "raw": {}, "source": "Error", "error": str(e)}

    return {**town, "collected": collected}


class DataManager:
    def __init__(self):
        try:
            from config import (
                CANDIDATES_FILE, COLLECTED_DIR,
                WALKSCORE_API_KEY, CENSUS_API_KEY,
                WEATHER_TARGET, OVERPASS_DELAY_SECONDS,
            )
            self.candidates_file = CANDIDATES_FILE
            self.collected_dir = COLLECTED_DIR
            self.config = {
                "walkscore_api_key": WALKSCORE_API_KEY,
                "census_api_key": CENSUS_API_KEY,
                "weather_target": WEATHER_TARGET,
                "overpass_delay": OVERPASS_DELAY_SECONDS,
            }
        except ImportError:
            self.candidates_file = os.path.join(ROOT, "data", "candidates.json")
            self.collected_dir = os.path.join(ROOT, "data", "collected")
            self.config = {}

        os.makedirs(self.collected_dir, exist_ok=True)

    def load_candidates(self) -> list[dict]:
        """Load all candidate towns from candidates.json."""
        data = _load_json(self.candidates_file)
        if not data:
            return []
        return data

    def _cache_path(self, town_id: str) -> str:
        return os.path.join(self.collected_dir, f"{town_id}.json")

    def is_collected(self, town_id: str) -> bool:
        return os.path.exists(self._cache_path(town_id))

    def load_collected(self, town_id: str) -> dict | None:
        return _load_json(self._cache_path(town_id))

    def save_collected(self, town: dict) -> None:
        _save_json(self._cache_path(town["id"]), town)

    def get_all_towns(self) -> list[dict]:
        """
        Return all towns with their collected data.
        Always overlays fresh description and culture_tags from candidates.json
        so that description updates don't require re-collection.
        Towns without cached data will have empty 'collected' dicts.
        """
        candidates = self.load_candidates()
        # Build a lookup of fresh metadata from candidates.json
        fresh_meta = {t["id"]: t for t in candidates}
        result = []
        for t in candidates:
            cached = self.load_collected(t["id"])
            if cached:
                # Overlay fresh metadata fields that may have changed
                meta = fresh_meta.get(t["id"], {})
                for field in ("description", "culture_tags", "region", "name", "state",
                              "population", "elevation_ft", "lat", "lon"):
                    if field in meta:
                        cached[field] = meta[field]
                result.append(cached)
            else:
                result.append({**t, "collected": {}})
        return result

    def get_collected_count(self) -> int:
        candidates = self.load_candidates()
        return sum(1 for t in candidates if self.is_collected(t["id"]))

    def is_data_collected(self) -> bool:
        """Returns True if at least 80% of towns have collected data."""
        candidates = self.load_candidates()
        if not candidates:
            return False
        collected = self.get_collected_count()
        return collected >= len(candidates) * 0.8

    def collect_all(
        self,
        progress_callback: Callable[[int, int, str], None] | None = None,
        force_refresh: bool = False,
    ) -> list[dict]:
        """
        Collect data for all towns. Uses cache for already-collected towns.

        Args:
            progress_callback: Called as (current, total, town_name) during collection.
            force_refresh: If True, re-collect even if cached.

        Returns:
            List of town dicts with 'collected' key.
        """
        candidates = self.load_candidates()
        results = []

        todo = []
        for t in candidates:
            if force_refresh or not self.is_collected(t["id"]):
                todo.append(t)
            else:
                cached = self.load_collected(t["id"])
                results.append(cached or {**t, "collected": {}})

        total = len(candidates)
        done = len(results)

        for i, town in enumerate(todo):
            if progress_callback:
                progress_callback(done + i, total, town["name"])

            try:
                collected_town = _collect_town(town, self.config)
                self.save_collected(collected_town)
                results.append(collected_town)
            except Exception as e:
                fallback = {**town, "collected": {}, "collection_error": str(e)}
                results.append(fallback)

        if progress_callback:
            progress_callback(total, total, "Complete")

        return results

    def collect_single(self, town_id: str, force: bool = False) -> dict | None:
        """Collect data for a single town by ID."""
        candidates = self.load_candidates()
        town = next((t for t in candidates if t["id"] == town_id), None)
        if not town:
            return None

        if not force and self.is_collected(town_id):
            return self.load_collected(town_id)

        result = _collect_town(town, self.config)
        self.save_collected(result)
        return result

    def clear_cache(self, town_id: str | None = None) -> None:
        """Clear cached data for one town or all towns."""
        if town_id:
            path = self._cache_path(town_id)
            if os.path.exists(path):
                os.remove(path)
        else:
            for f in os.listdir(self.collected_dir):
                if f.endswith(".json"):
                    os.remove(os.path.join(self.collected_dir, f))
