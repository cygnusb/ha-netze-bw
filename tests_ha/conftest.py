"""Path setup for the tests that run against a real Home Assistant.

Separate from `tests/`, which needs only pytest and aiohttp. Run the two
suites in separate pytest processes: the Home Assistant test package changes
the event loop handling that `tests/` relies on.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
