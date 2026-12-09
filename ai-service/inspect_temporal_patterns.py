import csv
from collections import Counter, defaultdict
from pathlib import Path

path = Path("ai-service/data/smartlog_training_data.csv")

with path.open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

daily_codes = defaultdict(Counter)
daily_actions = defaultdict(Counter)
hourly_counts = Counter()

for row in rows:
    timestamp = row["timestamp"]
    day = timestamp[:10]
    hour = timestamp[11:13]

    daily_codes[day][row["event_code"]] += 1
    daily_actions[day][row["event_action"]] += 1
    hourly_counts[(day, hour)] += 1

print("===== TOP EVENT CODES PER DAY =====")

for day in sorted(daily_codes):
    print(f"\n{day}")
    for code, count in daily_codes[day].most_common(10):
        print(f"  Event {code}: {count}")

print("\n===== TOP ACTIONS PER DAY =====")

for day in sorted(daily_actions):
    print(f"\n{day}")
    for action, count in daily_actions[day].most_common(8):
        print(f"  {action}: {count}")

print("\n===== HOURLY DISTRIBUTION =====")

for (day, hour), count in sorted(hourly_counts.items()):
    print(f"{day} {hour}:00 - {count}")

print("\n===== TEMPORAL INSPECTION COMPLETE =====")
