import csv
from collections import Counter, defaultdict
from pathlib import Path

path = Path("ai-service/data/smartlog_training_data.csv")

with path.open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

burst = [
    row for row in rows
    if row["timestamp"].startswith("2026-11-06T08:")
]

print("===== NOVEMBER 6, 08:00 BURST =====")
print("Total events:", len(burst))

minute_counts = Counter()
code_counts = Counter()
provider_counts = Counter()
action_counts = Counter()

for row in burst:
    minute_counts[row["timestamp"][:16]] += 1
    code_counts[row["event_code"]] += 1
    provider_counts[row["event_provider"]] += 1
    action_counts[row["event_action"]] += 1

print("\n===== EVENTS PER MINUTE =====")
for minute, count in sorted(minute_counts.items()):
    print(f"{minute}: {count}")

print("\n===== TOP EVENT CODES =====")
for value, count in code_counts.most_common(15):
    print(f"{value}: {count}")

print("\n===== TOP PROVIDERS =====")
for value, count in provider_counts.most_common(10):
    print(f"{value}: {count}")

print("\n===== TOP ACTIONS =====")
for value, count in action_counts.most_common(10):
    print(f"{value}: {count}")

print("\n===== TIMESTAMP DUPLICATION =====")
timestamp_counts = Counter(row["timestamp"] for row in burst)
print("Unique timestamps:", len(timestamp_counts))
print("Timestamps occurring more than once:",
      sum(1 for count in timestamp_counts.values() if count > 1))
print("Maximum events sharing one timestamp:",
      max(timestamp_counts.values(), default=0))

print("\n===== BURST INVESTIGATION COMPLETE =====")
