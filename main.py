"""Travion CLI entry point.

Usage:
    python main.py                              # uses data/sample_request.json
    python main.py path/to/your/request.json
"""

from __future__ import annotations

import sys
from pathlib import Path

from travion.orchestrator import run


def main() -> None:
    request_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/sample_request.json")
    run(request_path)


if __name__ == "__main__":
    main()
