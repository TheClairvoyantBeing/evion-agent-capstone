"""Pytest root conftest — adds the project root to sys.path.

This lets test modules in eval/ and tests/ import with absolute paths
(e.g. ``from eval.run_eval import ...``) regardless of the working directory
pytest is invoked from.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Insert the project root so both ``src.*`` and ``eval.*`` are importable.
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
