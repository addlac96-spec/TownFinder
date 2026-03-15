#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────
#  run.sh — Launch the "Finding Our New Home" dashboard
#  Run: bash run.sh
# ──────────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"

if [ ! -d "$VENV_DIR" ]; then
    echo "❌  Setup has not been run yet."
    echo "    Please run: bash setup.sh"
    exit 1
fi

echo ""
echo "🏡  Starting Finding Our New Home dashboard..."
echo "    Opening in your browser at http://localhost:8501"
echo "    Press Ctrl+C to stop."
echo ""

"$VENV_DIR/bin/streamlit" run "$SCRIPT_DIR/src/app.py" \
    --server.headless false \
    --browser.gatherUsageStats false \
    --theme.base light \
    --theme.primaryColor "#4a7c59"
