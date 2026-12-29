"""Export FoodWise chronological evaluation metrics to docs/evaluation.json."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from planner.dataset import load_metadata
from planner.forecasting import study

root = Path(__file__).resolve().parents[1]
_, _, ml_meta = study()
ds_meta = load_metadata()
payload = {"dataset": ds_meta, "evaluation": ml_meta}
(root / "docs").mkdir(exist_ok=True)
(root / "docs" / "evaluation.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print("Exported FoodWise evaluation.json -> winner:", ml_meta["winner"])
