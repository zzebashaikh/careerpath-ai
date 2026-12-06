#!/usr/bin/env python3
"""Ingest curated catalog into ChromaDB."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag.ingestion import ingest_catalog

if __name__ == "__main__":
    result = ingest_catalog()
    print("Ingestion result:", result)
    if not result.get("ok"):
        print("WARNING: Chroma upsert failed — keyword fallback will be used at runtime.")
        sys.exit(1)
