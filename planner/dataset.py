"""Validated meal-count records; one row per operating day."""
import csv
import io
from datetime import date
from pathlib import Path

COLUMNS = ("date", "expected_visitors", "holiday", "event", "prepared", "served", "unserved")
SAMPLE_PATH = Path(__file__).resolve().parent.parent / "data" / "synthetic_canteen.csv"
MAX_ROWS = 1500
MAX_BYTES = 1024 * 1024


def parse_csv(raw: bytes) -> list[dict]:
    if len(raw) > MAX_BYTES:
        raise ValueError("CSV must be at most 1 MB.")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if not reader.fieldnames or len(reader.fieldnames) != len(COLUMNS) or set(reader.fieldnames) != set(COLUMNS):
            raise ValueError("CSV columns must match the downloadable sample exactly.")
        records, seen = [], set()
        for line, row in enumerate(reader, start=2):
            if line > MAX_ROWS + 1:
                raise ValueError(f"CSV may contain at most {MAX_ROWS} rows.")
            try:
                if None in row or any(row[key] is None for key in COLUMNS):
                    raise ValueError()
                day = date.fromisoformat(row["date"])
                record = {"date": day.isoformat()}
                record.update({key: int(row[key]) for key in COLUMNS[1:]})
                if day in seen:
                    raise ValueError()
                if any(not 0 <= record[key] <= 100000 for key in COLUMNS[1:]):
                    raise ValueError()
                if any(record[key] not in (0, 1) for key in ("holiday", "event")):
                    raise ValueError()
                if record["served"] > record["prepared"]:
                    raise ValueError()
                if record["unserved"] and record["served"] != record["prepared"]:
                    raise ValueError()
            except (TypeError, ValueError, OverflowError):
                raise ValueError(f"Invalid or duplicate record on CSV line {line}. Check dates, counts and stockout rules.") from None
            seen.add(day)
            records.append(record)
    except (UnicodeDecodeError, csv.Error):
        raise ValueError("Upload a valid UTF-8 CSV file.") from None
    if len(records) < 60:
        raise ValueError("At least 60 distinct operating days are required.")
    return sorted(records, key=lambda row: row["date"])


def sample_records():
    return parse_csv(SAMPLE_PATH.read_bytes())
