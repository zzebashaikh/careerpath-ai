#!/usr/bin/env python3
"""Launch CareerPath AI Streamlit app."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
app = ROOT / "app" / "streamlit_app.py"

if __name__ == "__main__":
    raise SystemExit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(app)]))
