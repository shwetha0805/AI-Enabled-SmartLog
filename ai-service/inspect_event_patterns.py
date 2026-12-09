import csv
from collections import Counter, defaultdict
from pathlib import Path

path = Path("ai-service/data/smartlog_training_data.csv")

with path.open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

print("===== EVENT CODE vs ACTION =====")

mapping = defaultdict(Counter)

for row in rows:
    code = row["event_code"]
    action = row["event_action"]
    mapping[code][action] += 1

for code in ["4907", "5379", "11926", "4624", "4672", "4104", "4625"]:
    print(f"\nEvent Code: {code}")
    for action, count in mapping[code].most_common():
        print(f"  {action}: {count}")

print("\n===== EVENT ACTION 'None' SAMPLES =====")
none_rows = [
    row for row in rows
    if row["event_action"].strip().lower() == "none"
]

for row in none_rows[:5]:
    print({
        "event_code": row["event_code"],
        "provider": row["event_provider"],
        "channel": row["channel"],
        "log_level": row["log_level"],
        "outcome": row["outcome_audit"]
    })

print("\n===== DAILY EVENT COUNTS =====")
daily = Counter(row["timestamp"][:10] for row in rows)

for day, count in sorted(daily.items()):
    print(day, count)

print("\n===== UNIQUE CATEGORY COUNTS =====")
for field in [
    "event_code", "event_action", "event_provider",
    "channel", "log_level"
]:
    print(field, len(set(row[field] for row in rows)))

print("\n===== PATTERN INSPECTION COMPLETE =====")
