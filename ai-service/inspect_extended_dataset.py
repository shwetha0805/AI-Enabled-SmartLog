
import csv
import os
from collections import Counter

FILE = os.path.join(
    os.path.dirname(__file__),
    "data",
    "smartlog_training_data_extended.csv"
)

with open(FILE, "r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

total = len(rows)

print("===== EXTENDED DATASET OVERVIEW =====")
print("Total records:", total)
print("Total columns:", len(rows[0]))
print("Columns:", list(rows[0].keys()))

# Missing value analysis
print("\n===== MISSING VALUE ANALYSIS =====")

for column in rows[0].keys():
    missing = sum(
        1 for row in rows
        if not row.get(column, "").strip()
    )

    percentage = (missing / total) * 100

    print(
        f"{column}: {missing} "
        f"({percentage:.2f}%)"
    )

# Unique values
print("\n===== UNIQUE VALUE COUNTS =====")

for column in [
    "event_code",
    "event_action",
    "event_provider",
    "winlog_channel",
    "log_level",
    "winlog_event_data_ProcessName",
    "winlog_event_data_ObjectType",
    "host_name"
]:
    values = [
        row[column].strip()
        for row in rows
        if row.get(column, "").strip()
    ]

    print(f"{column}: {len(set(values))} unique values")

# Most frequent values
print("\n===== TOP PROCESS NAMES =====")

processes = Counter(
    row["winlog_event_data_ProcessName"].strip()
    for row in rows
    if row.get("winlog_event_data_ProcessName", "").strip()
)

for name, count in processes.most_common(15):
    print(count, ":", name)

print("\n===== TOP OBJECT TYPES =====")

object_types = Counter(
    row["winlog_event_data_ObjectType"].strip()
    for row in rows
    if row.get("winlog_event_data_ObjectType", "").strip()
)

for name, count in object_types.most_common(15):
    print(count, ":", name)

print("\n===== TOP SUBJECT SIDS =====")

subjects = Counter(
    row["winlog_event_data_SubjectUserSid"].strip()
    for row in rows
    if row.get("winlog_event_data_SubjectUserSid", "").strip()
)

for name, count in subjects.most_common(15):
    print(count, ":", name)

# Event 4907 verification in extracted CSV
print("\n===== EVENT 4907 CROSS-CHECK =====")

event_4907 = [
    row for row in rows
    if row.get("event_code", "").strip() == "4907"
]

print("Event 4907 records:", len(event_4907))

print(
    "Event 4907 processes:",
    Counter(
        row["winlog_event_data_ProcessName"]
        for row in event_4907
    ).most_common(10)
)

print(
    "Event 4907 object types:",
    Counter(
        row["winlog_event_data_ObjectType"]
        for row in event_4907
    )
)

print(
    "Event 4907 subject SIDs:",
    Counter(
        row["winlog_event_data_SubjectUserSid"]
        for row in event_4907
    )
)

print("\n===== INSPECTION COMPLETED =====")
