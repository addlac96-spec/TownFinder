# 🏡 Finding Our New Home

A personal research dashboard that scores and compares small towns across the US
to help you find the perfect place to live — tailored to your priorities.

---

## What This Tool Does

It scores **~100 small towns** across 10 categories using real data from free public sources:

| Category | Data Source |
|---|---|
| 🔒 Safety & Crime | FBI UCR 2022 / public crime indices |
| 🎓 School Quality | NCES Common Core of Data |
| 🌤️ Weather Match | Open-Meteo historical API |
| 🏥 Healthcare | CMS Hospital General Information |
| 🚗 City & Airport Access | Calculated from geographic data |
| 🏘️ Small Town Feel | Census population data |
| 🏛️ Things To Do / History | OpenStreetMap Overpass API |
| 🚶 Walkability | Walk Score API (or OSM proxy) |
| 🏡 Affordability | Zillow Research (ZHVI) |
| 🏔️ Weekend Destinations | OpenStreetMap |

You can drag sliders to adjust what matters most to you, and the rankings update instantly.

---

## Setup Instructions (Step by Step)

### Step 1 — Install Python

If you don't already have Python 3.9 or newer installed:
1. Go to [python.org/downloads](https://www.python.org/downloads/)
2. Download the latest version for macOS
3. Open the downloaded file and follow the installer

To check if Python is already installed: open **Terminal** and type:
```
python3 --version
```
If you see `Python 3.x.x`, you're good.

---

### Step 2 — Open Terminal in the Project Folder

1. Open the **Finder**
2. Navigate to the `town-finder` folder on your Desktop (inside "Finding Our New Home")
3. Right-click the folder → **New Terminal at Folder**

   *Or in Terminal, type:*
   ```
   cd ~/Desktop/Finding\ Our\ New\ Home/town-finder
   ```

---

### Step 3 — Run the Setup Script (one time only)

In Terminal, type:
```bash
bash setup.sh
```

This will:
- Create a virtual Python environment (your own isolated space for this app)
- Install all required packages
- Download hospital quality data from the US government

It takes 1–2 minutes. You'll see a ✅ when it's done.

---

### Step 4 — (Optional) Add Your Walk Score API Key

Walk Score provides a **free API key** that gives more accurate walkability scores.

1. Go to [walkscore.com/professional/api.php](https://www.walkscore.com/professional/api.php)
2. Sign up for a free account
3. Copy your API key
4. Open the file `config.py` in a text editor (TextEdit or similar)
5. Find the line that says:
   ```python
   WALKSCORE_API_KEY = ""
   ```
6. Replace it with your key:
   ```python
   WALKSCORE_API_KEY = "your-key-here"
   ```
7. Save the file

*This step is optional — the app works without it, using an OpenStreetMap proxy instead.*

---

### Step 5 — Launch the Dashboard

In Terminal, type:
```bash
bash run.sh
```

Your browser will automatically open to `http://localhost:8501`.

---

### Step 6 — Collect Data (First Run)

When the dashboard opens, you'll see a "Collect Data" button in the sidebar.

Click it — the app will start gathering data for all ~100 towns.
- A progress bar shows what's happening
- **First run takes 15–25 minutes** (it's fetching 7 years of weather data, hospital records, and map data for 100+ towns)
- All data is saved to your computer, so **future loads are instant**
- You can leave it running and come back

---

### Step 7 — Explore Your Results

Once data is collected, you'll have four views:

- **🗺️ Map** — See all towns on a color-coded map (green = high score)
- **📊 Rankings** — Sortable table with all scores
- **⚖️ Compare Towns** — Radar chart comparing up to 4 towns side-by-side
- **🔍 Town Detail** — Deep dive into any single town's data

**Customize your results:**
- Use the **sliders** in the sidebar to weight what matters most to you
- Use **filters** to narrow by region, population, or minimum score
- Rankings update instantly as you adjust sliders — no re-collecting needed

---

## Regions Included

The tool covers towns in these regions, all pre-selected for mountain proximity,
small-town feel, and access to a larger city:

- 🏔️ **Blue Ridge / Southern Appalachian** (NC, TN, VA) — Asheville area and beyond
- 🌿 **Shenandoah / Blue Ridge** (VA, WV) — Charlottesville corridor
- 🍂 **New England Foothills** (VT, MA, NH)
- 🗽 **Upstate New York / Catskills**
- ⛰️ **Colorado Front Range** (Denver / Colorado Springs foothills)
- 🌲 **Pacific Northwest** (OR, WA Cascades)
- 🦅 **Southwest Mountains** (CO, NM, AZ)
- 🐻 **Montana / Northern Rockies**
- 🌲 **Idaho / Inland Northwest**
- 🏕️ **Great Lakes** (MI, WI, IL)

---

## Refreshing Data

Data is cached to your computer. If you want updated data:
- Click **"Re-collect All"** in the sidebar (runs the full collection again)
- Or click **"Collect Data"** to only re-collect towns that don't have data yet

---

## Understanding the Scores

All scores are on a **0–10 scale**:
- **8.5–10** 🟢 Excellent
- **7.0–8.4** 🟡 Good
- **5.5–6.9** 🟠 Fair
- **0–5.4** 🔴 Poor

The **Overall Score** is a weighted average of all categories.
You control the weights with the sliders in the sidebar.

---

## Notes & Limitations

- Crime and school scores are **pre-researched estimates** based on FBI UCR 2022 data
  and NCES/state report card data. They are directionally correct but should be verified
  with current local sources before making a major decision.
- Weather scores are calculated from **7 years of historical data** (Open-Meteo).
- Hospital data is from **CMS Hospital General Information** (updated annually).
- Zillow home values are from the **Zillow Home Value Index** (updated monthly).
- Always visit places in person before deciding — data is a starting point, not a final answer!

---

## Stopping the Dashboard

In Terminal, press **Ctrl + C** to stop the dashboard.
To restart it later, just run `bash run.sh` again.

---

*Built with Python + Streamlit. All data from free public sources.*
