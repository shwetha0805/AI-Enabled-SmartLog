import argparse
import csv
import json
import math
import statistics
import time
import urllib.request
import urllib.error
from pathlib import Path


def percentile(values, percent):
    ordered = sorted(values)
    index = max(0, math.ceil(percent * len(ordered)) - 1)
    return ordered[index]


def main():
    parser = argparse.ArgumentParser(
        description="Pandas-free SmartLog Flask API benchmark."
    )
    parser.add_argument("--dataset", required=True)
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:5000/analyze"
    )
    parser.add_argument("--warmup", type=int, default=20)
    args = parser.parse_args()

    if args.warmup < 0:
        raise ValueError("Warm-up count cannot be negative.")

    dataset_path = Path(args.dataset)

    if not dataset_path.is_file():
        raise FileNotFoundError(dataset_path)

    with dataset_path.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)
        required = ["LogLevel", "EventType", "EventCode", "Message"]

        missing = [
            name for name in required
            if name not in (reader.fieldnames or [])
        ]

        if missing:
            raise ValueError(
                "Missing required CSV columns: " + str(missing)
            )

        rows = list(reader)

    if not rows:
        raise ValueError("Evaluation dataset is empty.")

    def send_request(row):
        payload = {
            "severity": row.get("LogLevel") or "LOW",
            "eventType": row.get("EventType") or "UNKNOWN",
            "eventCode": row.get("EventCode") or "UNKNOWN",
            "message": row.get("Message") or "",
            "outcome": "UNKNOWN",
            "channel": "Security",
            "logonType": "UNKNOWN"
        }

        body = json.dumps(payload).encode("utf-8")

        request = urllib.request.Request(
            args.url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        start = time.perf_counter()

        with urllib.request.urlopen(request, timeout=30) as response:
            response_body = response.read()

            if response.status != 200:
                raise RuntimeError(
                    "Unexpected HTTP status: " + str(response.status)
                )

            # Confirm that Flask returned valid JSON.
            json.loads(response_body.decode("utf-8"))

        return (time.perf_counter() - start) * 1000

    warmup_count = min(args.warmup, len(rows))

    print("Dataset records:", len(rows))
    print("API endpoint:", args.url)
    print("Warm-up requests:", warmup_count)

    print("\nChecking API warm-up requests...")

    for index in range(warmup_count):
        send_request(rows[index])

    print("Warm-up completed successfully.")
    print("\nStarting measured API requests...")

    latencies = []
    success_count = 0
    failure_count = 0
    first_errors = []

    total_start = time.perf_counter()

    for index, row in enumerate(rows, start=1):
        try:
            latency = send_request(row)
            latencies.append(latency)
            success_count += 1
        except Exception as error:
            failure_count += 1
            if len(first_errors) < 5:
                first_errors.append(
                    "Record " + str(index) + ": " + str(error)
                )

        if index % 5000 == 0:
            print(
                "Processed:",
                index,
                "/",
                len(rows),
                "| Successful:",
                success_count,
                "| Failed:",
                failure_count
            )

    total_seconds = time.perf_counter() - total_start

    print("\n===== SMARTLOG FLASK API BENCHMARK =====")
    print("Total dataset records:", len(rows))
    print("Warm-up requests:", warmup_count)
    print("Successful requests:", success_count)
    print("Failed requests:", failure_count)

    if latencies:
        print(
            "Average response time:",
            round(statistics.mean(latencies), 3), "ms"
        )
        print(
            "Median response time:",
            round(statistics.median(latencies), 3), "ms"
        )
        print(
            "P95 response time:",
            round(percentile(latencies, 0.95), 3), "ms"
        )
        print(
            "Minimum response time:",
            round(min(latencies), 3), "ms"
        )
        print(
            "Maximum response time:",
            round(max(latencies), 3), "ms"
        )
        print(
            "Throughput:",
            round(success_count / total_seconds, 2),
            "requests/second"
        )
    else:
        print("No successful measured API requests.")

    print(
        "Total benchmark duration:",
        round(total_seconds, 3), "seconds"
    )

    if first_errors:
        print("\nFirst request errors:")
        for error in first_errors:
            print(error)


if __name__ == "__main__":
    main()
