import csv
from collections import Counter
from pathlib import Path

path = Path("ai-service/data/smartlog_training_data.csv")

if not path.exists():
    raise FileNotFoundError(path)

with path.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    rows = list(reader)
    columns = reader.fieldnames

print("\n===== DATASET OVERVIEW =====")
print("Rows:", len(rows))
print("Columns:", columns)

print("\n===== MISSING VALUES =====")
for col in columns:
    missing = sum(
        1 for row in rows
        if not (row.get(col) or "").strip()
        or (row.get(col) or "").strip().upper() == "UNKNOWN"
    )
    print(f"{col}: {missing} ({missing / len(rows) * 100:.2f}%)")

for col in ["event_code", "event_action", "event_provider",
            "channel", "log_level", "outcome_audit"]:
    print(f"\n===== TOP VALUES: {col} =====")
    counts = Counter(
        (row.get(col) or "").strip() or "BLANK"
        for row in rows
    )
    for value, count in counts.most_common(15):
        print(f"{value}: {count}")

print("\n===== DUPLICATE DOCUMENT IDS =====")
ids = [row.get("document_id", "") for row in rows]
print("Duplicate IDs:", len(ids) - len(set(ids)))

print("\n===== TIMESTAMP RANGE =====")
timestamps = sorted(
    row["timestamp"] for row in rows
    if row.get("timestamp")
)
if timestamps:
    print("First:", timestamps[0])
    print("Last: ", timestamps[-1])

print("\n===== INSPECTION COMPLETE =====")
