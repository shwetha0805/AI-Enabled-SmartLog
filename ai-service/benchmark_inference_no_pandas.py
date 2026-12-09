import argparse
import csv
import time
from pathlib import Path

import joblib

BASE_DIR = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(
        description="Pandas-free SmartLog Isolation Forest inference benchmark."
    )
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--runs", type=int, default=100)
    args = parser.parse_args()

    if args.runs < 1:
        raise ValueError("Number of runs must be at least 1.")

    dataset_path = Path(args.dataset)

    if not dataset_path.is_file():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")

    required_columns = [
        "EventCode", "EventType", "Channel",
        "LogonType", "Outcome", "LogLevel"
    ]

    print("Loading evaluation dataset and model...")

    records = []

    with dataset_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        missing = [
            column for column in required_columns
            if column not in (reader.fieldnames or [])
        ]

        if missing:
            raise ValueError(f"Missing required dataset columns: {missing}")

        for row in reader:
            records.append({
                "event_code": row["EventCode"] or "UNKNOWN",
                "event_type": row["EventType"] or "UNKNOWN",
                "channel": row["Channel"] or "UNKNOWN",
                "logon_type": row["LogonType"] or "UNKNOWN",
                "outcome": row["Outcome"] or "UNKNOWN",
                "severity": row["LogLevel"] or "UNKNOWN"
            })

    if not records:
        raise ValueError("The evaluation dataset is empty.")

    model_path = BASE_DIR / "model" / "isolation_forest.joblib"
    vectorizer_path = BASE_DIR / "model" / "vectorizer.joblib"

    model = joblib.load(model_path)
    vectorizer = joblib.load(vectorizer_path)

    # Warm-up
    X = vectorizer.transform(records)
    warmup_size = min(100, len(records))

    model.predict(X[:warmup_size])
    model.decision_function(X[:warmup_size])

    durations = []

    print("Dataset records:", len(records))
    print("Running", args.runs, "benchmark iterations...")

    for _ in range(args.runs):
        start = time.perf_counter()

        X = vectorizer.transform(records)
        predictions = model.predict(X)
        scores = model.decision_function(X)

        durations.append(time.perf_counter() - start)

    average_seconds = sum(durations) / args.runs
    average_ms = average_seconds * 1000
    per_record_ms = average_ms / len(records)
    throughput = len(records) / average_seconds

    print("\n===== SMARTLOG AI INFERENCE BENCHMARK =====")
    print("Dataset records:", len(records))
    print("Benchmark iterations:", args.runs)
    print("Average batch processing time:", round(average_ms, 3), "ms")
    print("Average processing time per record:", round(per_record_ms, 6), "ms")
    print("Throughput:", round(throughput, 2), "records/second")
    print("Model: Isolation Forest")
    print("Measurement: Vectorization + prediction + anomaly scoring")


if __name__ == "__main__":
    main()
