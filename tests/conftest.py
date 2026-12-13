"""Gemeinsame Fixtures: das Depot-Netz, an dem jede Einheit von Hand geprüft wird (DEMO-PLAYBOOK §1b)."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("OMP_NUM_THREADS", "1")

from idw_netz import depot_net  # noqa: E402


@pytest.fixture
def depot():
    """Depot-Netz: s=0, a=1, b=2, c=3, t=4; Straßen e0 sa 2, e1 at 2, e2 sb 3, e3 bt 3, e4 sc 4, e5 ct 4, e6 ab 1.
    Handrechnung: fünf einfache Wege der Längen 4, 6, 6, 6, 8; Optimum 4 / 6 / 8 für k = 0 / 1 / 2; Kantenzusammenhang 3."""
    return depot_net()
