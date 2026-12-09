import csv
import joblib
from collections import Counter
from pathlib import Path

base = Path("ai-service")
data_path = base / "data" / "smartlog_training_data.csv"

model = joblib.load(base / "model" / "isolation_forest.joblib")
vectorizer = joblib.load(base / "model" / "vectorizer.joblib")

print("\n===== CURRENT SAVED MODEL =====")
print("Model type:", type(model).__name__)
print("Estimators:", model.n_estimators)
print("Contamination:", model.contamination)
print("Random state:", model.random_state)
print("Features expected:", model.n_features_in_)

print("\n===== SAVED VECTORIZER FEATURES =====")
for feature in vectorizer.get_feature_names_out():
    print(feature)

print("\n===== FULL TRAINING CSV EVENT CODE COUNTS =====")
with data_path.open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

print("Training CSV records:", len(rows))

counts = Counter(
    (row.get("event_code") or "UNKNOWN").strip()
    for row in rows
)

for code, count in counts.most_common():
    print(f"Event {code}: {count}")

print("\n===== TRAINING CSV EVENT ACTION COUNTS =====")
actions = Counter(
    (row.get("event_action") or "UNKNOWN").strip()
    for row in rows
)

for action, count in actions.most_common(15):
    print(f"{action}: {count}")

print("\n===== INSPECTION COMPLETE =====")
