import csv
from collections import Counter, defaultdict
from pathlib import Path

path = Path("ai-service/data/actual_isolation_forest_predictions.csv")

groups = defaultdict(Counter)
event_types = defaultdict(Counter)
outcomes = defaultdict(Counter)

with path.open("r", encoding="utf-8-sig", newline="") as f:
    for row in csv.DictReader(f):
        prediction = row["ModelPrediction"]
        code = row["EventCode"] or "UNKNOWN"
        event_type = row["EventType"] or "UNKNOWN"
        outcome = row["Outcome"] or "UNKNOWN"

        groups[code][prediction] += 1
        event_types[event_type][prediction] += 1
        outcomes[outcome][prediction] += 1

def display(title, data):
    print("\n=====", title, "=====")
    print(f"{'Category':38} {'Total':>8} {'Normal':>8} {'Anomaly':>8} {'Anomaly %':>11}")
    for name, counts in sorted(
        data.items(),
        key=lambda item: item[1]["ANOMALY"],
        reverse=True
    ):
        normal = counts["NORMAL"]
        anomaly = counts["ANOMALY"]
        total = normal + anomaly
        rate = anomaly / total * 100 if total else 0
        print(f"{name[:38]:38} {total:8} {normal:8} {anomaly:8} {rate:10.2f}%")

display("EVENT CODE DISTRIBUTION", groups)
display("EVENT TYPE DISTRIBUTION", event_types)
display("OUTCOME DISTRIBUTION", outcomes)
