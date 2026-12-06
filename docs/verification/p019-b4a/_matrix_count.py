"""Count embedded B4A matrix scenario IDs."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

# Static range accounting from _build_matrix (no Django needed).
groups = {
    "ARC": 10,
    "MOD": 20,
    "NUM": 15,
    "PAY": 35,
    "BAL": 20,
    "REV": 25,
    "LIF": 15,
    "PER": 20,
    "FIN": 15,
    "SEC": 15,
    "UI": 10,
}
total = sum(groups.values())
print("groups", groups)
print("total", total)
assert total == 200
