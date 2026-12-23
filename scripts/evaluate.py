"""Recompute the synthetic holdout evaluation from the repository root."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from planner.dataset import sample_records
from planner.forecasting import analyze

if __name__ == "__main__":
    print(json.dumps(analyze(sample_records()), indent=2))
