import csv
import joblib
import numpy as np
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATASET = BASE_DIR / "data" / "smartlog_event_evaluation.csv"
OUTPUT = BASE_DIR / "data" / "actual_isolation_forest_predictions.csv"

FEATURE_MAP = {
    "event_code": "EventCode",
    "event_type": "EventType",
    "channel": "Channel",
    "logon_type": "LogonType",
    "outcome": "Outcome",
    "severity": "LogLevel"
}

with DATASET.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    rows = list(reader)

if not rows:
    raise ValueError("Dataset is empty.")

features = []
for row in rows:
    features.append({
        feature: str(row.get(column) or "UNKNOWN")
        for feature, column in FEATURE_MAP.items()
    })

model = joblib.load(BASE_DIR / "model" / "isolation_forest.joblib")
vectorizer = joblib.load(BASE_DIR / "model" / "vectorizer.joblib")

X = vectorizer.transform(features)

predictions = model.predict(X)
scores = model.score_samples(X)
decision_scores = model.decision_function(X)

anomaly_count = int(np.sum(predictions == -1))
normal_count = int(np.sum(predictions == 1))

output_fields = list(rows[0].keys()) + [
    "ModelPrediction",
    "ModelPredictionCode",
    "AnomalyScore",
    "DecisionFunctionScore"
]

with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=output_fields)
    writer.writeheader()

    for i, row in enumerate(rows):
        result = dict(row)
        result["ModelPrediction"] = (
            "ANOMALY" if predictions[i] == -1 else "NORMAL"
        )
        result["ModelPredictionCode"] = int(predictions[i])
        result["AnomalyScore"] = float(scores[i])
        result["DecisionFunctionScore"] = float(decision_scores[i])
        writer.writerow(result)

print("\n===== ACTUAL ISOLATION FOREST MODEL OUTPUTS =====")
print("Total records:", len(rows))
print("Normal predictions:", normal_count)
print("Anomaly predictions:", anomaly_count)
print("Anomaly percentage:", round(anomaly_count / len(rows) * 100, 2), "%")

print("\n===== ACTUAL MODEL SCORE DISTRIBUTION =====")
print("Minimum anomaly score:", round(float(scores.min()), 6))
print("Maximum anomaly score:", round(float(scores.max()), 6))
print("Average anomaly score:", round(float(scores.mean()), 6))
print("Minimum decision score:", round(float(decision_scores.min()), 6))
print("Maximum decision score:", round(float(decision_scores.max()), 6))

print("\n===== TOP 20 MOST ANOMALOUS RECORDS =====")
indices = np.argsort(scores)[:20]

for i in indices:
    print(
        "EventCode:", rows[i].get("EventCode"),
        "| EventType:", rows[i].get("EventType"),
        "| Outcome:", rows[i].get("Outcome"),
        "| Prediction:", "ANOMALY" if predictions[i] == -1 else "NORMAL",
        "| AnomalyScore:", round(float(scores[i]), 6),
        "| DecisionScore:", round(float(decision_scores[i]), 6)
    )

print("\nCSV saved to:", OUTPUT)
