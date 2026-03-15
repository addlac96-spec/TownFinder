#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────
#  setup.sh — First-time setup for "Finding Our New Home" dashboard
#  Run once: bash setup.sh
# ──────────────────────────────────────────────────────────────────
set -e

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║       Finding Our New Home — Setup Script                ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

# ── Check Python version ──────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
    echo "❌  Python 3 is not installed."
    echo "    Please install it from https://www.python.org/downloads/ and re-run this script."
    exit 1
fi

PY_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
PY_MAJOR=$(python3 -c 'import sys; print(sys.version_info.major)')
PY_MINOR=$(python3 -c 'import sys; print(sys.version_info.minor)')

echo "✅  Found Python $PY_VERSION"

if [ "$PY_MAJOR" -lt 3 ] || ([ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 9 ]); then
    echo "❌  Python 3.9 or higher is required. You have $PY_VERSION."
    echo "    Please upgrade Python at https://www.python.org/downloads/"
    exit 1
fi

# ── Create virtual environment ────────────────────────────────────
VENV_DIR="$(dirname "$0")/.venv"
if [ ! -d "$VENV_DIR" ]; then
    echo ""
    echo "📦  Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
    echo "✅  Virtual environment created."
else
    echo "✅  Virtual environment already exists."
fi

# ── Activate and install packages ────────────────────────────────
echo ""
echo "📦  Installing required packages (this may take 1–2 minutes)..."
"$VENV_DIR/bin/pip" install --quiet --upgrade pip
"$VENV_DIR/bin/pip" install --quiet -r "$(dirname "$0")/requirements.txt"
echo "✅  All packages installed."

# ── Create data directories ───────────────────────────────────────
mkdir -p "$(dirname "$0")/data/collected"
mkdir -p "$(dirname "$0")/data/static"
echo "✅  Data directories ready."

# ── Download CMS Hospital data ────────────────────────────────────
HOSPITAL_FILE="$(dirname "$0")/data/static/hospitals.csv"
if [ ! -f "$HOSPITAL_FILE" ]; then
    echo ""
    echo "🏥  Downloading hospital quality data from CMS (one-time download)..."
    curl -sL "https://data.cms.gov/provider-data/sites/default/files/resources/092256becd267d9eeccf73bf7d16c46b_1724263723/Hospital_General_Information.csv" \
         -o "$HOSPITAL_FILE" || {
        echo "⚠️   Could not download hospital data. Healthcare scores will use estimates."
        echo "    You can manually download from: https://data.cms.gov/provider-data/dataset/xubh-q36u"
    }
    if [ -f "$HOSPITAL_FILE" ]; then
        echo "✅  Hospital data downloaded."
    fi
else
    echo "✅  Hospital data already present."
fi

# ── Done ──────────────────────────────────────────────────────────
echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║   ✅  Setup complete!                                    ║"
echo "║                                                          ║"
echo "║   OPTIONAL: Add your Walk Score API key to config.py    ║"
echo "║   (free signup at walkscore.com/professional/api.php)   ║"
echo "║                                                          ║"
echo "║   To start the dashboard, run:                          ║"
echo "║       bash run.sh                                        ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
