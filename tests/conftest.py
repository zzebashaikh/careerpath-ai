import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Keep unit/integration tests fast and deterministic (live Ollama covered in manual audit)
os.environ.setdefault("CAREERPATH_FORCE_DETERMINISTIC", "1")
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
