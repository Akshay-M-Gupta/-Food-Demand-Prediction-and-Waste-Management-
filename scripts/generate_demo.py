"""Generate reproducible, entirely synthetic daily canteen data."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(42)
target = Path(__file__).resolve().parents[1] / "data" / "synthetic_canteen.csv"
with target.open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["date", "expected_visitors", "holiday", "event", "prepared", "served", "unserved"])
    for i in range(365):
        day = date(2025, 1, 1) + timedelta(days=i)
        holiday = int(i % 29 == 0 or day.weekday() == 6)
        event = int(i % 17 == 0 and not holiday)
        visitors = max(20, int(190 - 80 * holiday - 45 * (day.weekday() >= 5) + 65 * event + rng.gauss(0, 20)))
        demand = max(0, round(0.68 * visitors + 0.0011 * visitors ** 2 + 12 * event + rng.gauss(0, 12)))
        prepared = max(0, round(180 - 35 * (day.weekday() >= 5) + rng.gauss(0, 15)))
        writer.writerow([day.isoformat(), visitors, holiday, event, prepared, min(prepared, demand), max(0, demand - prepared)])
