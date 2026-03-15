"""
Finding Our New Home — Streamlit Dashboard
"""
import os
import sys

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.data_manager import DataManager
from src.scorer import rank_towns, CATEGORY_LABELS
from src.collectors.weather import _score_weather
from config import DEFAULT_WEIGHTS, WEATHER_TARGET

# ─────────────────────────────────────────────────────────────────
#  Preset weight profiles
# ─────────────────────────────────────────────────────────────────
PRESET_PROFILES = {
    "🏔️ Outdoor": {
        "safety": 10, "schools": 6, "weather": 22, "healthcare": 8,
        "city_access": 8, "small_town": 10, "things_to_do": 16,
        "walkability": 5, "real_estate": 5, "weekend_trips": 10,
    },
    "🎓 Family": {
        "safety": 22, "schools": 25, "weather": 10, "healthcare": 15,
        "city_access": 10, "small_town": 8, "things_to_do": 4,
        "walkability": 4, "real_estate": 10, "weekend_trips": 2,
    },
    "🏛️ Culture": {
        "safety": 12, "schools": 8, "weather": 10, "healthcare": 10,
        "city_access": 14, "small_town": 14, "things_to_do": 22,
        "walkability": 10, "real_estate": 6, "weekend_trips": 4,
    },
    "💰 Value": {
        "safety": 15, "schools": 12, "weather": 10, "healthcare": 12,
        "city_access": 16, "small_town": 10, "things_to_do": 6,
        "walkability": 4, "real_estate": 22, "weekend_trips": 3,
    },
}

SLIDER_HELP = {
    "safety": "Crime rates vs. national average. Based on FBI data bundled per town.",
    "schools": "School quality from graduation rates and test proficiency scores.",
    "weather": "How well the climate matches your preferred summer/winter/snowfall targets.",
    "healthcare": "Proximity and quality of hospitals using CMS star ratings.",
    "city_access": "Distance to a major metro area and commercial airport.",
    "small_town": "Community size and density. Ideal range is 3,000–20,000 people.",
    "things_to_do": "Historic sites, parks, tourism attractions, and restaurants nearby.",
    "walkability": "How many daily needs can be reached on foot from downtown.",
    "real_estate": "Home affordability. Lower median price = higher score.",
    "weekend_trips": "National parks, mountains, and scenic areas within a 2–3 hour drive.",
}

SLIDER_GROUPS = {
    "🏘️ Community & Safety": ["safety", "schools", "healthcare", "small_town"],
    "🌿 Lifestyle & Nature": ["weather", "things_to_do", "walkability", "weekend_trips"],
    "📍 Location & Cost": ["city_access", "real_estate"],
}

# ── State income tax reference data ──────────────────────────────
STATE_TAX = {
    "AK": ("0%", "none", "No state income tax. No sales tax."),
    "AL": ("2–5%", "graduated", ""),
    "AR": ("2–4.4%", "graduated", ""),
    "AZ": ("2.5%", "flat", ""),
    "CA": ("1–13.3%", "graduated", "Highest rate in the US."),
    "CO": ("4.4%", "flat", ""),
    "CT": ("3–6.99%", "graduated", ""),
    "DE": ("0–6.6%", "graduated", "No sales tax."),
    "FL": ("0%", "none", "No state income tax."),
    "GA": ("5.49%", "flat", ""),
    "HI": ("1.4–11%", "graduated", ""),
    "IA": ("3.8–5.7%", "graduated", ""),
    "ID": ("5.8%", "flat", ""),
    "IL": ("4.95%", "flat", ""),
    "IN": ("3.05%", "flat", ""),
    "KS": ("3.1–5.7%", "graduated", ""),
    "KY": ("4%", "flat", ""),
    "LA": ("1.85–4.25%", "graduated", ""),
    "MA": ("5%", "flat", ""),
    "MD": ("2–5.75%", "graduated", "Plus county income tax."),
    "ME": ("5.8–7.15%", "graduated", ""),
    "MI": ("4.25%", "flat", ""),
    "MN": ("5.35–9.85%", "graduated", ""),
    "MO": ("4.7%", "flat", ""),
    "MS": ("5%", "flat", ""),
    "MT": ("4.7–5.9%", "graduated", "No sales tax."),
    "NC": ("4.5%", "flat", ""),
    "ND": ("0–2.5%", "graduated", "Very low top rate."),
    "NE": ("2.46–5.84%", "graduated", ""),
    "NH": ("0%", "none", "No income tax on wages. No sales tax."),
    "NJ": ("1.4–10.75%", "graduated", ""),
    "NM": ("1.7–5.9%", "graduated", ""),
    "NV": ("0%", "none", "No state income tax."),
    "NY": ("4–10.9%", "graduated", ""),
    "OH": ("2.765–3.99%", "graduated", ""),
    "OK": ("0.25–4.75%", "graduated", ""),
    "OR": ("4.75–9.9%", "graduated", "No sales tax."),
    "PA": ("3.07%", "flat", ""),
    "RI": ("3.75–5.99%", "graduated", ""),
    "SC": ("3–6.5%", "graduated", ""),
    "SD": ("0%", "none", "No state income tax."),
    "TN": ("0%", "none", "No income tax on wages."),
    "TX": ("0%", "none", "No state income tax."),
    "UT": ("4.65%", "flat", ""),
    "VA": ("2–5.75%", "graduated", ""),
    "VT": ("3.35–8.75%", "graduated", ""),
    "WA": ("0%", "none", "No income tax. 7% capital gains tax on high earners."),
    "WI": ("3.5–7.65%", "graduated", ""),
    "WV": ("2.36–5.12%", "graduated", ""),
    "WY": ("0%", "none", "No state income tax."),
}

# ─────────────────────────────────────────────────────────────────
#  Page configuration
# ─────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Finding Our New Home",
    page_icon="🏡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────
#  Custom CSS — typography, cards, tab styling, pill buttons
# ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Source+Sans+3:wght@400;500;600&display=swap');

/* Base fonts */
html, body, [class*="css"], .stMarkdown, .stCaption, p, label, div {
    font-family: 'Source Sans 3', sans-serif !important;
}

/* Headings */
h1, h2, h3 { font-family: 'Playfair Display', serif !important; }

/* Root palette */
:root {
    --primary:   #4a7c59;
    --dark:      #2d5a3d;
    --light-bg:  #f7f9f6;
    --card-bg:   #ffffff;
    --border:    #d4e5d9;
    --text:      #1a2e22;
    --muted:     #6b7c72;
    --accent:    #8b6914;
}

/* Main header */
.main-header {
    background: linear-gradient(135deg, #2d5a3d 0%, #4a7c59 60%, #6aaa7e 100%);
    color: white;
    padding: 2rem 2.2rem 1.6rem;
    border-radius: 14px;
    margin-bottom: 1.2rem;
}
.main-header h1 {
    color: white !important;
    margin: 0;
    font-size: 2.1rem;
    letter-spacing: -0.01em;
}
.main-header p {
    color: rgba(255,255,255,0.82);
    margin: 0.35rem 0 0 0;
    font-size: 1rem;
}

/* Active tab underline */
[data-baseweb="tab"][aria-selected="true"] {
    border-bottom: 3px solid #4a7c59 !important;
    color: #2d5a3d !important;
    font-weight: 600 !important;
}
[data-baseweb="tab"]:hover { color: #4a7c59 !important; }

/* Section card header */
.sec-card {
    border-left: 4px solid var(--primary);
    background: linear-gradient(90deg, #f0f7f2 0%, transparent 80%);
    border-radius: 0 8px 8px 0;
    padding: 7px 14px;
    margin: 18px 0 10px 0;
}
.sec-card span {
    font-family: 'Playfair Display', serif !important;
    font-weight: 700;
    color: var(--dark);
    font-size: 1.05rem;
}

/* Town hero */
.town-hero {
    background: linear-gradient(135deg, #f0f7f2 0%, #e5f0e8 100%);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.8rem 2rem 1.4rem;
    margin-bottom: 1.2rem;
}
.town-hero-name {
    font-family: 'Playfair Display', serif !important;
    font-size: 2rem;
    font-weight: 700;
    color: var(--text);
    margin: 0 0 0.25rem 0;
    line-height: 1.2;
}
.town-hero-meta {
    font-size: 0.9rem;
    color: var(--muted);
    margin-bottom: 0.9rem;
}

/* Score pill */
.score-pill {
    display: inline-block;
    padding: 5px 18px;
    border-radius: 24px;
    font-family: 'Playfair Display', serif !important;
    font-size: 1.35rem;
    font-weight: 700;
    color: white;
    margin-bottom: 0.9rem;
    letter-spacing: 0.01em;
}

/* Score bar (inside hero) */
.score-bar-track {
    height: 8px;
    background: #d4e5d9;
    border-radius: 4px;
    margin: 6px 0 14px 0;
    max-width: 320px;
}
.score-bar-fill {
    height: 8px;
    border-radius: 4px;
}

/* Town cards (map top 10) */
.town-card {
    background: white;
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1rem 1.2rem;
    margin-bottom: 0.6rem;
    display: flex;
    align-items: flex-start;
    gap: 1rem;
}
.town-card:hover {
    border-color: var(--primary);
    box-shadow: 0 2px 10px rgba(74,124,89,0.14);
}
.rank-circle {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'Playfair Display', serif !important;
    font-size: 1rem;
    font-weight: 700;
    color: white;
    flex-shrink: 0;
    margin-top: 2px;
}

/* Filter status bar */
.filter-bar {
    background: #f0f4f1;
    border-radius: 8px;
    padding: 0.45rem 1rem;
    font-size: 0.88rem;
    color: #4a5c50;
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    flex-wrap: wrap;
}
.filter-tag {
    background: var(--primary);
    color: white;
    border-radius: 12px;
    padding: 1px 10px;
    font-size: 0.78rem;
    font-weight: 600;
}

/* Learn More pill links */
a.link-pill {
    display: inline-block;
    background: #f0f4f1;
    color: var(--dark) !important;
    border: 1.5px solid var(--primary);
    border-radius: 20px;
    padding: 5px 16px;
    font-size: 0.85rem;
    font-weight: 600;
    text-decoration: none !important;
    margin: 4px;
    transition: all 0.18s;
}
a.link-pill:hover {
    background: var(--primary);
    color: white !important;
    text-decoration: none !important;
}

/* Hospital list */
.hospital-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 5px 0;
    border-bottom: 1px solid #eef2ee;
    font-size: 0.88rem;
}
.hospital-row:last-child { border-bottom: none; }

/* Score colors */
.score-high { color: #2d6a4f; }
.score-mid  { color: #b8860b; }
.score-low  { color: #c0392b; }

/* Onboarding card */
.onboard-card {
    background: linear-gradient(135deg, #f0f7f2 0%, #e8f4e8 100%);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 2.5rem 2.5rem;
    text-align: center;
    margin: 2rem auto;
    max-width: 640px;
}
.onboard-card h2 {
    font-family: 'Playfair Display', serif !important;
    color: var(--dark);
    margin-bottom: 0.5rem;
}

/* Hide streamlit chrome */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
#  Helper functions
# ─────────────────────────────────────────────────────────────────
def score_color(score: float) -> str:
    if score >= 7.5:
        return "#2d6a4f"
    elif score >= 5.5:
        return "#b8860b"
    else:
        return "#c0392b"


def format_price(price) -> str:
    if price is None:
        return "N/A"
    p = int(price)
    if p >= 1_000_000:
        return f"${p/1_000_000:.1f}M"
    elif p >= 1_000:
        return f"${p:,}"
    return f"${p}"


def section_header(icon: str, title: str) -> None:
    st.markdown(
        f'<div class="sec-card"><span>{icon} {title}</span></div>',
        unsafe_allow_html=True,
    )


def rank_circle_color(rank: int) -> str:
    if rank == 1:
        return "#b8860b"   # gold
    elif rank == 2:
        return "#6b7c72"   # silver
    elif rank == 3:
        return "#8b5a2b"   # bronze
    return "#4a7c59"


@st.cache_resource
def get_data_manager():
    return DataManager()


def load_and_score(dm: DataManager, weights: dict, weather_target=None) -> pd.DataFrame:
    towns = dm.get_all_towns()
    towns_with_data = [t for t in towns if t.get("collected")]
    if not towns_with_data:
        return pd.DataFrame()
    # Live re-score weather using custom preferences (no re-collection needed)
    if weather_target:
        for town in towns_with_data:
            stats = town.get("collected", {}).get("weather", {}).get("raw", {})
            if stats:
                new_score = _score_weather(stats, weather_target)
                town["collected"]["weather"]["score"] = new_score
    ranked = rank_towns(towns_with_data, weights)
    return pd.DataFrame(ranked)


# ─────────────────────────────────────────────────────────────────
#  Global setup (before sidebar so dm is available everywhere)
# ─────────────────────────────────────────────────────────────────
dm = get_data_manager()

# Collect all culture tags from candidates for sidebar filter
_all_culture_tags = sorted(set(
    tag
    for t in dm.load_candidates()
    for tag in t.get("culture_tags", [])
))

# Shortlist (favorites) — persisted in session_state
if "shortlist" not in st.session_state:
    st.session_state["shortlist"] = set()

# ─────────────────────────────────────────────────────────────────
#  Sidebar
# ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🏡 Customize Your Search")
    st.markdown("---")

    # ── Preset profiles ───────────────────────────────────────────
    st.markdown("**Quick presets** — click to auto-set weights:")
    p_cols = st.columns(2)
    for i, (pname, pweights) in enumerate(PRESET_PROFILES.items()):
        with p_cols[i % 2]:
            if st.button(pname, use_container_width=True, key=f"preset_{i}"):
                for k, v in pweights.items():
                    st.session_state[f"weight_{k}"] = v
                st.rerun()

    st.markdown("---")
    st.markdown("### Priority Weights")
    st.caption("Drag to weight what matters most. Rankings update instantly.")

    # ── Grouped slider expanders ──────────────────────────────────
    weights = {}
    for group_label, group_keys in SLIDER_GROUPS.items():
        with st.expander(group_label, expanded=True):
            for key in group_keys:
                label = CATEGORY_LABELS.get(key, key)
                weights[key] = st.slider(
                    label,
                    min_value=0,
                    max_value=30,
                    value=DEFAULT_WEIGHTS.get(key, 10),
                    step=1,
                    key=f"weight_{key}",
                    help=SLIDER_HELP.get(key, ""),
                )

    st.markdown("---")

    # ── Weather preferences ───────────────────────────────────────
    with st.expander("🌡️ Weather Preferences", expanded=False):
        st.caption("Set your ideal climate. Weather scores update live — no re-collection needed.")
        wtgt_summer = st.slider(
            "Ideal Summer High (°F)", 60, 100,
            WEATHER_TARGET.get("summer_high_f", 82),
            key="wtgt_summer",
            help="Avg daytime high in June–August. 75°F = mild, 90°F+ = hot.",
        )
        wtgt_winter = st.slider(
            "Ideal Winter Low (°F)", -10, 55,
            WEATHER_TARGET.get("winter_low_f", 26),
            key="wtgt_winter",
            help="Avg overnight low in Dec–Feb. Lower = colder, snowier winters.",
        )
        wtgt_snow = st.slider(
            "Ideal Annual Snowfall (in)", 0, 100,
            WEATHER_TARGET.get("annual_snowfall_in", 20),
            key="wtgt_snow",
            help="0 = no snow preferred, 20 = light dustings, 60+ = ski country.",
        )
        wtgt_sun = st.slider(
            "Min Sunshine Hrs / Year", 800, 2800,
            WEATHER_TARGET.get("min_sunshine_hours", 1600),
            step=50,
            key="wtgt_sun",
            help="CA averages ~2,600 hrs/yr. Northeast averages ~2,000-2,200.",
        )

    st.markdown("### Filters")

    regions_all = [
        "All Regions",
        "Blue Ridge / Southern Appalachian",
        "Shenandoah / Blue Ridge",
        "Southwest Virginia / Appalachian",
        "New England Foothills",
        "Upstate New York",
        "Colorado Front Range",
        "Colorado Mountain West",
        "Southwest Mountains",
        "Pacific Northwest",
        "Montana / Northern Rockies",
        "Idaho / Inland Northwest",
        "Great Lakes",
        "Ozark Mountains",
    ]
    region_filter = st.selectbox("Region", regions_all)

    pop_range = st.slider(
        "Population Range",
        min_value=500,
        max_value=60000,
        value=(500, 60000),
        step=500,
        format="%d",
    )

    min_score = st.slider(
        "Minimum Overall Score",
        min_value=0.0,
        max_value=10.0,
        value=0.0,
        step=0.5,
    )

    max_airport_miles = st.slider(
        "Max Distance to Airport (miles)",
        min_value=10,
        max_value=200,
        value=200,
        step=5,
    )

    culture_tag_filter = st.multiselect(
        "Culture Tags",
        options=_all_culture_tags,
        default=[],
        placeholder="e.g. Historic, Arts, Outdoor…",
        help="Show only towns that have ALL selected tags.",
    )

    shortlist_only = st.checkbox(
        "❤️ My Shortlist Only",
        value=False,
        help="Show only towns you've added to your shortlist.",
    )

    st.markdown("---")
    collected_count = dm.get_collected_count()
    total_count = len(dm.load_candidates())
    st.markdown(f"**Data:** {collected_count}/{total_count} towns collected")

    col1, col2 = st.columns(2)
    with col1:
        refresh_btn = st.button("Collect Data", type="primary", use_container_width=True)
    with col2:
        force_btn = st.button("Re-collect All", use_container_width=True)


# ─────────────────────────────────────────────────────────────────
#  Header
# ─────────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>🏡 Finding Our New Home</h1>
    <p>Research tool for finding the perfect small town — scored across 10 criteria based on your priorities.</p>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────
#  Data Collection
# ─────────────────────────────────────────────────────────────────
if refresh_btn or force_btn:
    force = force_btn
    candidates = dm.load_candidates()
    remaining = [t for t in candidates if force or not dm.is_collected(t["id"])]

    if not remaining and not force:
        st.success("All towns already have data! Use 'Re-collect All' to refresh.")
    else:
        st.markdown(f"### Collecting data for {len(remaining)} towns...")
        st.caption(
            "Uses free APIs: Open-Meteo, OpenStreetMap, CMS hospitals, Zillow Research. "
            "First run: 15–25 min. Future loads are instant from cache."
        )
        progress_bar = st.progress(0)
        status_text = st.empty()

        def update_progress(current: int, total: int, town_name: str):
            pct = int(current / max(total, 1) * 100)
            progress_bar.progress(pct)
            if current < total:
                status_text.markdown(f"⏳ **{current}/{total}** — Collecting: *{town_name}*")
            else:
                status_text.markdown(f"✅ **Complete!** All {total} towns processed.")

        dm.collect_all(progress_callback=update_progress, force_refresh=force)
        st.success("Collection complete! Your results are ready.")
        st.rerun()


# ─────────────────────────────────────────────────────────────────
#  Empty / onboarding state
# ─────────────────────────────────────────────────────────────────
if not dm.is_data_collected():
    st.markdown("""
<div class="onboard-card">
    <h2>Ready to find your town?</h2>
    <p style="color:#4a5c50;font-size:1.05rem;margin:0.5rem 0 1.5rem 0">
        Click <strong>Collect Data</strong> in the sidebar to start.<br>
        The tool gathers free public data for 94 hand-picked small towns across the US.
    </p>
    <div style="display:flex;justify-content:center;gap:2rem;flex-wrap:wrap;margin-bottom:1.5rem">
        <div style="text-align:center">
            <div style="font-size:1.8rem">🌤️</div>
            <div style="font-size:0.82rem;color:#6b7c72;margin-top:4px">7-year weather<br>history</div>
        </div>
        <div style="text-align:center">
            <div style="font-size:1.8rem">🏥</div>
            <div style="font-size:0.82rem;color:#6b7c72;margin-top:4px">Hospital quality<br>(CMS data)</div>
        </div>
        <div style="text-align:center">
            <div style="font-size:1.8rem">🏛️</div>
            <div style="font-size:0.82rem;color:#6b7c72;margin-top:4px">Historic sites<br>& attractions</div>
        </div>
        <div style="text-align:center">
            <div style="font-size:1.8rem">🏡</div>
            <div style="font-size:0.82rem;color:#6b7c72;margin-top:4px">Home values<br>(Zillow)</div>
        </div>
        <div style="text-align:center">
            <div style="font-size:1.8rem">🚶</div>
            <div style="font-size:0.82rem;color:#6b7c72;margin-top:4px">Walkability<br>(OpenStreetMap)</div>
        </div>
    </div>
    <p style="color:#6b7c72;font-size:0.88rem">
        ⏱️ First run takes 15–25 minutes &nbsp;·&nbsp; ✅ All data is free &nbsp;·&nbsp;
        💾 Saved to your computer permanently
    </p>
</div>
""", unsafe_allow_html=True)
    st.stop()


# ─────────────────────────────────────────────────────────────────
#  Load & filter
# ─────────────────────────────────────────────────────────────────
custom_weather_target = {
    "summer_high_f": st.session_state.get("wtgt_summer", WEATHER_TARGET.get("summer_high_f", 82)),
    "winter_low_f": st.session_state.get("wtgt_winter", WEATHER_TARGET.get("winter_low_f", 26)),
    "annual_snowfall_in": st.session_state.get("wtgt_snow", WEATHER_TARGET.get("annual_snowfall_in", 20)),
    "min_sunshine_hours": st.session_state.get("wtgt_sun", WEATHER_TARGET.get("min_sunshine_hours", 1600)),
    "target_sunshine_hrs": 2200,
}

df = load_and_score(dm, weights, weather_target=custom_weather_target)

if df.empty:
    st.warning("No scored towns available. Try collecting data first.")
    st.stop()

mask = pd.Series([True] * len(df), index=df.index)
if region_filter != "All Regions":
    mask &= df["region"] == region_filter
mask &= df["population"].between(pop_range[0], pop_range[1])
mask &= df["overall_score"] >= min_score
mask &= df["airport_distance_miles"] <= max_airport_miles
if culture_tag_filter:
    mask &= df["culture_tags"].apply(
        lambda tags: all(t in tags for t in culture_tag_filter)
    )
if shortlist_only and st.session_state["shortlist"]:
    mask &= df["id"].isin(st.session_state["shortlist"])

filtered_df = df[mask].copy()

if filtered_df.empty:
    st.warning("No towns match your current filters. Try relaxing the filters in the sidebar.")
    st.stop()

# ── Filter status bar (replaces old summary stats row) ────────────
active_filters = []
if region_filter != "All Regions":
    active_filters.append(f"📍 {region_filter}")
if pop_range != (500, 60000):
    active_filters.append(f"👥 {pop_range[0]:,}–{pop_range[1]:,} people")
if min_score > 0:
    active_filters.append(f"⭐ Score ≥ {min_score}")
if max_airport_miles < 200:
    active_filters.append(f"✈️ Airport ≤ {max_airport_miles} mi")
if culture_tag_filter:
    active_filters.append(f"🏷️ {', '.join(culture_tag_filter[:2])}{'…' if len(culture_tag_filter) > 2 else ''}")
shortlist_count = len(st.session_state["shortlist"])
if shortlist_only:
    active_filters.append(f"❤️ Shortlist ({shortlist_count})")

tags_html = "".join(
    f"<span class='filter-tag'>{f}</span>" for f in active_filters
)
top1 = filtered_df.iloc[0]
st.markdown(
    f"<div class='filter-bar'>Showing <strong>{len(filtered_df)}</strong> of {len(df)} towns"
    f"&nbsp;·&nbsp; Top pick: <strong>{top1['name']}, {top1['state']}</strong>"
    f" ({top1['overall_score']:.1f}/10) {tags_html}</div>",
    unsafe_allow_html=True,
)

# ─────────────────────────────────────────────────────────────────
#  Tabs
# ─────────────────────────────────────────────────────────────────
tab_map, tab_rankings, tab_compare, tab_detail = st.tabs(
    ["🗺️ Map", "📊 Rankings", "⚖️ Compare Towns", "🔍 Town Detail"]
)

town_options = [f"{r['name']}, {r['state']}" for _, r in filtered_df.iterrows()]

# ── MAP TAB ────────────────────────────────────────────────────────
with tab_map:
    map_col, _ = st.columns([6, 1])
    with map_col:
        color_options = {
            "Overall Score": "overall_score",
            "Safety": "score_safety",
            "Weather Match": "score_weather",
            "Affordability": "score_real_estate",
            "Things To Do": "score_things_to_do",
            "Healthcare": "score_healthcare",
            "School Quality": "score_schools",
            "Walkability": "score_walkability",
        }
        color_by_label = st.selectbox(
            "Color pins by:",
            list(color_options.keys()),
            index=0,
        )
    color_col = color_options[color_by_label]

    # Pin size scaled by population
    pop_min = filtered_df["population"].min()
    pop_max = filtered_df["population"].max()
    pop_range_span = max(1, pop_max - pop_min)
    pin_sizes = [
        6 + (p - pop_min) / pop_range_span * 12
        for p in filtered_df["population"]
    ]

    fig = px.scatter_mapbox(
        filtered_df,
        lat="lat",
        lon="lon",
        color=color_col,
        size=pin_sizes,
        size_max=18,
        hover_name="name",
        hover_data={
            "state": True,
            "overall_score": ":.1f",
            "score_safety": ":.1f",
            "score_schools": ":.1f",
            "score_weather": ":.1f",
            "population": ":,",
            "lat": False,
            "lon": False,
        },
        color_continuous_scale=["#c0392b", "#e67e22", "#f1c40f", "#27ae60", "#1a6b3c"],
        range_color=[4, 9],
        mapbox_style="open-street-map",
        zoom=4,
        center={"lat": 39.5, "lon": -93},
        labels={
            "overall_score": "Overall Score",
            "score_safety": "Safety",
            "score_schools": "Schools",
            "score_weather": "Weather",
        },
    )
    fig.update_layout(
        height=560,
        margin={"r": 0, "t": 0, "l": 0, "b": 0},
        coloraxis_colorbar=dict(
            title=color_by_label,
            tickvals=[4, 5, 6, 7, 8, 9],
        ),
    )
    st.plotly_chart(fig, use_container_width=True)

    # Top 10 cards
    st.markdown("#### Top 10 Towns")
    st.caption("Pin size = population. Click 'View Detail' to open a full town profile.")

    for _, row in filtered_df.head(10).iterrows():
        rank = int(row["rank"])
        sc = row["overall_score"]
        color = score_color(sc)
        rc_color = rank_circle_color(rank)
        desc = row.get("description", "")
        desc_short = desc[:130] + "…" if len(desc) > 130 else desc

        c_rank, c_info, c_stats, c_btn = st.columns([1, 5, 3, 2])
        with c_rank:
            st.markdown(
                f"<div class='rank-circle' style='background:{rc_color}'>{rank}</div>",
                unsafe_allow_html=True,
            )
        with c_info:
            in_shortlist = row["id"] in st.session_state["shortlist"]
            heart = "❤️" if in_shortlist else "🤍"
            st.markdown(
                f"**{row['name']}, {row['state']}** &nbsp;"
                f"<span style='color:{color};font-weight:700;font-size:1.15rem'>{sc:.1f}</span>/10"
                f"&nbsp;<span style='font-size:0.85rem'>{heart}</span>",
                unsafe_allow_html=True,
            )
            st.caption(desc_short)
        with c_stats:
            st.caption(
                f"Pop: {row['population']:,}  ·  "
                f"Elev: {row['elevation_ft']:,} ft  ·  "
                f"Airport: {row['airport_distance_miles']:.0f} mi"
            )
        with c_btn:
            if st.button("View Detail →", key=f"detail_nav_{row['id']}", use_container_width=True):
                st.session_state["detail_town"] = f"{row['name']}, {row['state']}"
                st.rerun()
            in_sl = row["id"] in st.session_state["shortlist"]
            sl_label = "❤️ Saved" if in_sl else "🤍 Save"
            if st.button(sl_label, key=f"sl_map_{row['id']}", use_container_width=True):
                if in_sl:
                    st.session_state["shortlist"].discard(row["id"])
                else:
                    st.session_state["shortlist"].add(row["id"])
                st.rerun()

        st.markdown("<hr style='margin:4px 0;border-color:#eef0ee'>", unsafe_allow_html=True)


# ── RANKINGS TAB ──────────────────────────────────────────────────
with tab_rankings:
    st.markdown("### All Towns — Ranked by Your Priorities")
    st.caption("Click column headers to sort. Adjust weights in the sidebar to re-rank instantly.")

    show_all_cols = st.toggle("Show all score columns", value=False)

    # Dynamically pick top 3 weighted score columns
    top_weight_keys = sorted(weights.keys(), key=lambda k: weights[k], reverse=True)[:3]
    top_score_cols = [f"score_{k}" for k in top_weight_keys]
    top_score_labels = {f"score_{k}": CATEGORY_LABELS[k] for k in top_weight_keys}

    all_score_display = {
        "score_safety": "Safety",
        "score_schools": "Schools",
        "score_weather": "Weather",
        "score_healthcare": "Healthcare",
        "score_city_access": "City Access",
        "score_small_town": "Small Town",
        "score_things_to_do": "Things To Do",
        "score_walkability": "Walkability",
        "score_real_estate": "Affordability",
        "score_weekend_trips": "Wknd Trips",
    }

    if show_all_cols:
        score_col_map = all_score_display
    else:
        score_col_map = top_score_labels

    display_cols = {
        "rank": "#",
        "name": "Town",
        "state": "ST",
        "overall_score": "Overall",
        **score_col_map,
        "median_home_price": "Med. Price",
        "population": "Population",
        "region": "Region",
    }

    table_df = filtered_df[list(display_cols.keys())].rename(columns=display_cols).copy()
    table_df["Population"] = table_df["Population"].apply(lambda x: f"{int(x):,}")
    table_df["Med. Price"] = table_df["Med. Price"].apply(format_price)

    score_display_labels = ["Overall"] + list(score_col_map.values())

    def color_score(val):
        try:
            v = float(val)
            if v >= 8.0:
                return "background-color:#d4edda;color:#155724"
            elif v >= 6.5:
                return "background-color:#fff3cd;color:#856404"
            elif v >= 5.0:
                return "background-color:#ffe5d0;color:#7d3c00"
            else:
                return "background-color:#f8d7da;color:#721c24"
        except Exception:
            return ""

    styled = table_df.style.applymap(color_score, subset=score_display_labels)
    st.dataframe(styled, use_container_width=True, height=580)

    csv = filtered_df.drop(columns=["_collected"], errors="ignore").to_csv(index=False)
    st.download_button(
        "⬇️ Download as CSV",
        data=csv,
        file_name="town_rankings.csv",
        mime="text/csv",
    )


# ── COMPARE TAB ───────────────────────────────────────────────────
with tab_compare:
    st.markdown("### Side-by-Side Town Comparison")
    st.caption("Pick 2–4 towns you're curious about to compare across all categories.")

    # Shortlist preload button
    shortlisted_options = [
        f"{r['name']}, {r['state']}"
        for _, r in filtered_df.iterrows()
        if r["id"] in st.session_state["shortlist"]
    ]
    if shortlisted_options:
        if st.button(f"❤️ Load My Shortlist ({len(shortlisted_options)} towns)", use_container_width=False):
            st.session_state["compare_selection"] = shortlisted_options[:4]
            st.rerun()

    # Initialize compare selection in session state
    if "compare_selection" not in st.session_state:
        st.session_state["compare_selection"] = []

    selected_names = st.multiselect(
        "Choose towns to compare",
        options=town_options,
        default=[n for n in st.session_state.get("compare_selection", []) if n in town_options],
        max_selections=4,
        placeholder="Search for towns…",
        key="compare_multiselect",
    )
    st.session_state["compare_selection"] = selected_names

    if not selected_names:
        st.markdown("""
<div style="text-align:center;padding:3rem 0;color:#6b7c72">
    <div style="font-size:2.5rem;margin-bottom:0.5rem">⚖️</div>
    <p style="font-size:1.05rem">Select 2–4 towns above to compare them side by side.<br>
    Try your top picks from the Rankings or Map tab.</p>
</div>
""", unsafe_allow_html=True)
    else:
        compare_df = filtered_df[
            filtered_df.apply(lambda r: f"{r['name']}, {r['state']}", axis=1).isin(selected_names)
        ]

        categories = list(CATEGORY_LABELS.values())
        score_keys = [f"score_{k}" for k in CATEGORY_LABELS.keys()]
        colors = ["#4a7c59", "#e67e22", "#3498db", "#9b59b6"]

        fig_radar = go.Figure()
        for i, (_, row) in enumerate(compare_df.iterrows()):
            values = [row.get(sk, 0) for sk in score_keys]
            values_closed = values + [values[0]]
            cats_closed = categories + [categories[0]]
            fig_radar.add_trace(go.Scatterpolar(
                r=values_closed,
                theta=cats_closed,
                fill="toself",
                name=f"{row['name']}, {row['state']}",
                line_color=colors[i % len(colors)],
                fillcolor=colors[i % len(colors)],
                opacity=0.15,
                line=dict(width=2.5),
            ))

        fig_radar.update_layout(
            polar=dict(
                radialaxis=dict(visible=True, range=[0, 10], tickvals=[2, 4, 6, 8, 10]),
                angularaxis=dict(tickfont=dict(size=11, family="Source Sans 3")),
            ),
            showlegend=True,
            height=460,
            margin=dict(t=20, b=20, l=20, r=20),
            legend=dict(orientation="h", yanchor="bottom", y=-0.18, font=dict(family="Source Sans 3")),
        )
        st.plotly_chart(fig_radar, use_container_width=True)

        # Key differences callout
        if len(compare_df) >= 2:
            diffs = []
            for key, label in CATEGORY_LABELS.items():
                vals = {row["name"]: row.get(f"score_{key}", 0) for _, row in compare_df.iterrows()}
                leader = max(vals, key=vals.get)
                spread = max(vals.values()) - min(vals.values())
                if spread >= 1.5:
                    diffs.append((spread, leader, label, max(vals.values()), min(vals.values())))
            diffs.sort(reverse=True)
            if diffs:
                diff_items = "".join(
                    f"<li><strong>{leader}</strong> leads in {label} "
                    f"({hi:.1f} vs {lo:.1f})</li>"
                    for _, leader, label, hi, lo in diffs[:4]
                )
                st.markdown(
                    f"<div style='background:#f0f7f2;border-left:4px solid #4a7c59;border-radius:0 8px 8px 0;"
                    f"padding:0.9rem 1.2rem;margin:0.5rem 0 1rem 0'>"
                    f"<strong style='color:#2d5a3d'>Key differences:</strong>"
                    f"<ul style='margin:0.4rem 0 0 0;padding-left:1.2rem;color:#1a2e22'>{diff_items}</ul>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

        # Detailed score table
        st.markdown("#### Score Breakdown")
        compare_records = []
        for key, label in CATEGORY_LABELS.items():
            row_data = {"Category": label}
            for _, r in compare_df.iterrows():
                row_data[f"{r['name']}, {r['state']}"] = round(r.get(f"score_{key}", 0), 1)
            compare_records.append(row_data)
        comp_table = pd.DataFrame(compare_records).set_index("Category")
        st.dataframe(comp_table, use_container_width=True)

        # Key facts
        st.markdown("#### Key Facts")
        fact_cols = st.columns(len(compare_df))
        for i, (_, row) in enumerate(compare_df.iterrows()):
            with fact_cols[i]:
                sc = row["overall_score"]
                color = score_color(sc)
                st.markdown(
                    f"<div style='font-family:Playfair Display,serif;font-size:1.25rem;"
                    f"font-weight:700;color:#1a2e22'>{row['name']}, {row['state']}</div>"
                    f"<div style='color:{color};font-size:1.6rem;font-weight:700'>{sc:.1f}</div>"
                    f"<div style='color:#6b7c72;font-size:0.82rem'>out of 10</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(f"**Region:** {row['region']}")
                st.markdown(f"**Population:** {int(row['population']):,}")
                st.markdown(f"**Elevation:** {int(row['elevation_ft']):,} ft")
                st.markdown(f"**Nearest City:** {row['metro_name']} ({row['metro_distance_miles']:.0f} mi)")
                st.markdown(f"**Airport:** {row['airport_code']} ({row['airport_distance_miles']:.0f} mi)")
                st.markdown(f"**Med. Home Price:** {format_price(row['median_home_price'])}")
                st.markdown("---")
                st.caption(row.get("description", "")[:220] + "…" if len(row.get("description", "")) > 220 else row.get("description", ""))


# ── DETAIL TAB ────────────────────────────────────────────────────
with tab_detail:
    st.markdown("### Town Deep Dive")

    # Pre-select from Map "View Detail" button
    detail_default = st.session_state.get("detail_town", town_options[0] if town_options else None)
    detail_idx = 0
    if detail_default and detail_default in town_options:
        detail_idx = town_options.index(detail_default)

    town_select = st.selectbox(
        "Select a town",
        options=town_options,
        index=detail_idx,
        key="town_detail_select",
    )
    # Sync session state
    st.session_state["detail_town"] = town_select

    detail_rows = filtered_df[
        filtered_df.apply(lambda r: f"{r['name']}, {r['state']}", axis=1) == town_select
    ]
    if detail_rows.empty:
        st.warning("Town not found in filtered results.")
        st.stop()

    row = detail_rows.iloc[0]
    collected = row.get("_collected", {})
    sc = row["overall_score"]
    color = score_color(sc)
    bar_width = int(sc / 10 * 100)

    # ── Hero section ──────────────────────────────────────────────
    culture_tags = row.get("culture_tags", [])
    tag_html = " ".join(
        f"<span style='background:#e8f4e8;color:#2d6a4f;padding:2px 10px;border-radius:12px;"
        f"font-size:0.8rem;font-weight:600;white-space:nowrap'>{t}</span>"
        for t in culture_tags
    )

    st.markdown(f"""
<div class="town-hero">
    <div class="town-hero-name">{row['name']}, {row['state']}</div>
    <div class="town-hero-meta">
        {row['region']} &nbsp;·&nbsp; Pop. {int(row['population']):,}
        &nbsp;·&nbsp; {int(row['elevation_ft']):,} ft elevation
    </div>
    <div class="score-pill" style="background:{color}">{sc:.1f} / 10</div>
    <div class="score-bar-track">
        <div class="score-bar-fill" style="background:{color};width:{bar_width}%"></div>
    </div>
    <div style="font-style:italic;color:#2d3a2f;line-height:1.6;margin-bottom:0.9rem">
        {row.get('description', '')}
    </div>
    <div>{tag_html}</div>
</div>
""", unsafe_allow_html=True)

    # Shortlist toggle in hero
    detail_in_sl = row["id"] in st.session_state["shortlist"]
    sl_icon = "❤️ Remove from Shortlist" if detail_in_sl else "🤍 Add to Shortlist"
    if st.button(sl_icon, key="detail_shortlist_btn"):
        if detail_in_sl:
            st.session_state["shortlist"].discard(row["id"])
        else:
            st.session_state["shortlist"].add(row["id"])
        st.rerun()

    # Quick stats
    q1, q2, q3, q4, q5 = st.columns(5)
    q1.metric("Nearest City", row["metro_name"])
    q2.metric("City Distance", f"{row['metro_distance_miles']:.0f} mi")
    q3.metric("Airport", row["airport_code"])
    q4.metric("Airport Distance", f"{row['airport_distance_miles']:.0f} mi")
    q5.metric("Med. Home Price", format_price(row["median_home_price"]))

    st.markdown("<div style='margin:1.2rem 0 0.4rem 0'></div>", unsafe_allow_html=True)

    # ── Score breakdown — horizontal bar chart ────────────────────
    section_header("📊", "Score Breakdown")

    cat_items = [
        (CATEGORY_LABELS[k], row.get(f"score_{k}", 0))
        for k in CATEGORY_LABELS
    ]
    cat_items.sort(key=lambda x: x[1], reverse=True)
    cat_labels_chart = [x[0] for x in cat_items]
    cat_scores_chart = [x[1] for x in cat_items]
    bar_colors = [score_color(s) for s in cat_scores_chart]

    fig_bar = go.Figure(go.Bar(
        x=cat_scores_chart,
        y=cat_labels_chart,
        orientation="h",
        marker_color=bar_colors,
        text=[f"  {s:.1f}" for s in cat_scores_chart],
        textposition="outside",
        textfont=dict(size=13, family="Source Sans 3"),
        cliponaxis=False,
    ))
    fig_bar.update_layout(
        height=310,
        xaxis=dict(range=[0, 11.5], showgrid=False, showticklabels=False, zeroline=False),
        yaxis=dict(autorange="reversed", showgrid=False, tickfont=dict(size=12, family="Source Sans 3")),
        margin=dict(l=0, r=60, t=10, b=10),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        bargap=0.35,
    )
    st.plotly_chart(fig_bar, use_container_width=True)

    # ── Two-column detail sections ────────────────────────────────
    col_left, col_right = st.columns(2)

    with col_left:
        # Weather
        weather_data = collected.get("weather", {})
        if weather_data.get("raw"):
            section_header("🌤️", "Climate")
            wr = weather_data["raw"]
            wm1, wm2, wm3 = st.columns(3)
            wm1.metric("Summer High", f"{wr.get('avg_summer_high_f', 'N/A')}°F")
            wm2.metric("Winter Low", f"{wr.get('avg_winter_low_f', 'N/A')}°F")
            wm3.metric("Annual Snow", f"{wr.get('annual_snowfall_inches', 'N/A')}\"")
            wm4, wm5 = st.columns(2)
            wm4.metric("Sunshine hrs/yr", f"{wr.get('annual_sunshine_hours', 'N/A')}")
            wm5.metric("Fall Temp Swing", f"{wr.get('fall_temp_swing_f', 'N/A')}°F")

            # Monthly temperature chart (available after re-collection)
            monthly_high = wr.get("monthly_avg_high_f", {})
            monthly_low = wr.get("monthly_avg_low_f", {})
            if monthly_high and monthly_low:
                months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
                highs = [monthly_high.get(m) for m in months]
                lows = [monthly_low.get(m) for m in months]
                fig_climate = go.Figure()
                fig_climate.add_trace(go.Bar(
                    x=months, y=highs,
                    name="Avg High °F",
                    marker_color="#e07040",
                    opacity=0.85,
                ))
                fig_climate.add_trace(go.Bar(
                    x=months, y=lows,
                    name="Avg Low °F",
                    marker_color="#4a7c99",
                    opacity=0.85,
                ))
                fig_climate.update_layout(
                    barmode="group",
                    height=200,
                    margin=dict(l=0, r=0, t=4, b=0),
                    legend=dict(orientation="h", y=1.15, font=dict(size=10)),
                    yaxis=dict(title="°F", tickfont=dict(size=10)),
                    xaxis=dict(tickfont=dict(size=10)),
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig_climate, use_container_width=True)

            st.caption(f"Source: {weather_data.get('source', 'Open-Meteo')}")

        # Healthcare
        health_data = collected.get("healthcare", {})
        if health_data.get("raw"):
            section_header("🏥", "Healthcare")
            hr = health_data["raw"]
            overall_hc = health_data.get("score", 0)
            access_s = hr.get("access_score")
            quality_s = hr.get("quality_score")
            if access_s is not None and quality_s is not None:
                hm1, hm2, hm3 = st.columns(3)
                hm1.metric("Access", f"{access_s} / 10", help="Proximity + count of hospitals within 30 mi")
                hm2.metric("Quality", f"{quality_s} / 10", help="Average CMS star rating of nearby hospitals")
                hm3.metric("Overall", f"{overall_hc} / 10")
            else:
                hm1, hm2 = st.columns(2)
                hm1.metric("Hospitals within 30mi", hr.get("hospitals_within_30mi", "N/A"))
                hm2.metric("Overall Score", f"{overall_hc} / 10")

            nearest_name = hr.get("nearest_hospital_name", "")
            nearest_mi = hr.get("nearest_hospital_miles")
            if nearest_mi is not None:
                label_str = f" — {nearest_name}" if nearest_name else ""
                st.markdown(f"**Nearest hospital:** {nearest_mi} mi{label_str}")

            nearest_4star = hr.get("nearest_4star_hospital_miles")
            nearest_4star_name = hr.get("nearest_4star_name", "")
            if nearest_4star and nearest_4star < 900:
                st.markdown(f"**Nearest 4★ hospital:** {nearest_4star_name} ({nearest_4star:.0f} mi)")

            top = hr.get("top_hospitals", [])
            if top:
                st.markdown("**Nearby hospitals:**")
                for h in top[:5]:
                    rating = h.get("rating")
                    stars = "★" * rating if rating else "N/R"
                    st.markdown(
                        f"<div class='hospital-row'>"
                        f"<span>{h['name']} <span style='color:#6b7c72'>({h['distance_miles']} mi)</span></span>"
                        f"<span style='color:#b8860b'>{stars}</span></div>",
                        unsafe_allow_html=True,
                    )

    with col_right:
        # Things to do
        things_data = collected.get("things_to_do", {})
        if things_data.get("raw"):
            section_header("🏛️", "Things To Do & History")
            tr = things_data["raw"]
            tc1, tc2 = st.columns(2)
            tc1.metric("Historic Sites (30mi)", tr.get("historic_sites", "N/A"))
            tc2.metric("Tourism Attractions", tr.get("tourism_attractions", "N/A"))
            tc3, tc4 = st.columns(2)
            tc3.metric("Parks & Reserves", tr.get("parks_nature", "N/A"))
            tc4.metric("Restaurants (5mi)", tr.get("restaurants", "N/A"))
            st.caption("Source: OpenStreetMap")

        # Walkability
        walk_data = collected.get("walkability", {})
        if walk_data.get("raw") and not walk_data["raw"].get("error"):
            section_header("🚶", "Walkability")
            wr2 = walk_data["raw"]
            cat_scores = wr2.get("category_scores", {})
            if cat_scores:
                wc1, wc2, wc3 = st.columns(3)
                wc1.metric("Daily Needs", f"{cat_scores.get('daily_needs', '?')} / 10",
                           help="Grocery, pharmacy, cafe within 10-min walk")
                wc2.metric("Dining & Services", f"{cat_scores.get('dining', '?')} / 10",
                           help="Restaurants, bars, bank, library within 10-min walk")
                wc3.metric("Recreation", f"{cat_scores.get('recreation', '?')} / 10",
                           help="Parks, gyms, transit within 20-min walk")

            w5 = wr2.get("within_5min_walk", {})
            w10 = wr2.get("within_10min_walk", {})
            w20 = wr2.get("within_20min_walk", {})
            rows_text = []
            g5 = w5.get("daily_needs", 0)
            g10 = w10.get("daily_needs", 0)
            d10 = w10.get("dining", 0)
            d20 = w20.get("dining", 0)
            svc = w10.get("services", 0)
            parks = w20.get("recreation", 0)
            transit = w20.get("transit", 0)
            if g5:
                rows_text.append(f"**{g5}** daily-needs shops within 5-min walk")
            elif g10:
                rows_text.append(f"**{g10}** daily-needs shops within 10-min walk")
            if d10:
                rows_text.append(f"**{d10}** restaurants/bars within 10-min walk")
            elif d20:
                rows_text.append(f"**{d20}** restaurants/bars within 20-min walk")
            if svc:
                rows_text.append(f"**{svc}** bank/library/service(s) within 10-min walk")
            if parks:
                rows_text.append(f"**{parks}** park(s) / recreation spots within 20-min walk")
            if transit:
                rows_text.append(f"**{transit}** transit stop(s) within 20-min walk")
            for line in rows_text:
                st.markdown(f"· {line}")
            st.caption("Source: OpenStreetMap (multi-ring)")

        # Real estate
        re_data = collected.get("real_estate", {})
        if re_data.get("raw"):
            section_header("🏡", "Real Estate")
            rer = re_data["raw"]
            price = rer.get("median_home_value") or row.get("median_home_price")
            if price:
                st.metric("Median Home Value", format_price(price))
            st.caption(f"Source: {re_data.get('source', 'Zillow Research')}")

        # Safety
        crime_data = collected.get("crime", {})
        if crime_data.get("raw"):
            section_header("🔒", "Safety")
            cr = crime_data["raw"]
            crime_score = crime_data.get("score", 0)
            c_color = score_color(crime_score)
            st.markdown(
                f"Safety score: <span style='color:{c_color};font-weight:700;font-size:1.25rem'>"
                f"{crime_score:.1f} / 10</span>",
                unsafe_allow_html=True,
            )
            st.caption(f"Source: {crime_data.get('source', 'FBI UCR')}")
            if cr.get("note"):
                st.caption(cr["note"])

        # State Tax & Cost of Living
        state_abbr = row["state"]
        tax_info = STATE_TAX.get(state_abbr)
        section_header("💵", "State Tax & Finances")
        if tax_info:
            rate, tax_type, notes = tax_info
            no_tax = tax_type == "none"
            rate_color = "#2d6a4f" if no_tax else ("#b8860b" if tax_type == "flat" else "#555")
            st.markdown(
                f"**{state_abbr} Income Tax:** "
                f"<span style='color:{rate_color};font-weight:700;font-size:1.1rem'>{rate}</span>"
                f" &nbsp;{'✅ No income tax' if no_tax else f'({tax_type})'}",
                unsafe_allow_html=True,
            )
            if notes:
                st.caption(notes)
            st.caption("Source: State revenue departments (2024–2025 rates)")

    # ── Find Similar Towns ────────────────────────────────────────
    section_header("🔍", "Find Similar Towns")
    score_keys = [f"score_{k}" for k in CATEGORY_LABELS.keys()]
    current_vec = [row.get(k, 0) for k in score_keys]
    similarities = []
    for _, other in filtered_df.iterrows():
        if other["id"] == row["id"]:
            continue
        other_vec = [other.get(k, 0) for k in score_keys]
        dist = sum((a - b) ** 2 for a, b in zip(current_vec, other_vec)) ** 0.5
        similarities.append((dist, other))
    similarities.sort(key=lambda x: x[0])
    sim_cols = st.columns(4)
    for i, (dist, sim_row) in enumerate(similarities[:4]):
        with sim_cols[i]:
            sim_sc = sim_row["overall_score"]
            sim_color = score_color(sim_sc)
            tags = sim_row.get("culture_tags", [])[:2]
            tag_str = " · ".join(tags) if tags else ""
            st.markdown(
                f"<div style='background:#f7f9f6;border:1px solid #d4e5d9;border-radius:10px;"
                f"padding:0.8rem;text-align:center'>"
                f"<div style='font-family:Playfair Display,serif;font-weight:700;font-size:0.95rem;"
                f"color:#1a2e22'>{sim_row['name']}</div>"
                f"<div style='color:#6b7c72;font-size:0.78rem'>{sim_row['state']} · "
                f"#{int(sim_row['rank'])}</div>"
                f"<div style='color:{sim_color};font-size:1.3rem;font-weight:700;margin:4px 0'>"
                f"{sim_sc:.1f}</div>"
                f"<div style='color:#6b7c72;font-size:0.75rem'>{tag_str}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if st.button("View →", key=f"sim_nav_{sim_row['id']}_{i}", use_container_width=True):
                st.session_state["detail_town"] = f"{sim_row['name']}, {sim_row['state']}"
                st.rerun()

    st.markdown("<div style='margin:1.5rem 0 0.5rem 0'></div>", unsafe_allow_html=True)
    section_header("🔗", "Learn More")
    name_enc = row["name"].replace(" ", "-")
    name_plus = row["name"].replace(" ", "+")
    state = row["state"]
    st.markdown(
        f'<a class="link-pill" href="https://www.city-data.com/city/{name_enc}-{state}.html" target="_blank">City-Data Profile</a>'
        f'<a class="link-pill" href="https://www.neighborhoodscout.com/{state.lower()}/{name_enc.lower()}/crime" target="_blank">NeighborhoodScout</a>'
        f'<a class="link-pill" href="https://www.walkscore.com/{state}/{name_enc}" target="_blank">Walk Score</a>'
        f'<a class="link-pill" href="https://www.zillow.com/{name_enc.lower()}-{state.lower()}/" target="_blank">Zillow</a>'
        f'<a class="link-pill" href="https://en.wikipedia.org/wiki/{name_plus.replace("+","_")},_{state}" target="_blank">Wikipedia</a>',
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────
#  Footer
# ─────────────────────────────────────────────────────────────────
st.markdown("<div style='margin-top:2rem'></div>", unsafe_allow_html=True)
st.markdown("""
<div style='text-align:center;color:#9aaa9f;font-size:0.8rem;padding:1rem 0;
    border-top:1px solid #e0e7e3'>
    Data sources: Open-Meteo · CMS Hospitals · OpenStreetMap · Zillow Research · FBI UCR · NCES<br>
    Scores are research estimates for comparative purposes. Always verify with local sources before making decisions.
</div>
""", unsafe_allow_html=True)
