#!/usr/bin/env python3
"""Start the Coursera Career Catalog MCP server (stdio)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.mcp_server.server import main

if __name__ == "__main__":
    main()
