import json
import urllib.request
from collections import Counter

url = "http://localhost:9200/smartlog-windows/_search"

payload = {
    "size": 1000,
    "sort": [{"@timestamp": "desc"}],
    "_source": [
        "event.code",
        "event.action",
        "event.outcome",
        "event.provider",
        "winlog.channel",
        "winlog.event_data.SubjectUserName",
        "winlog.event_data.TargetUserName",
        "winlog.event_data.ProcessName",
        "winlog.event_data.LogonType",
        "winlog.event_data.IpAddress",
        "winlog.event_data.ScriptBlockText",
        "winlog.event_data.ReadOperation",
        "log.level"
    ],
    "query": {"match_all": {}}
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

with urllib.request.urlopen(request, timeout=60) as response:
    result = json.loads(response.read().decode("utf-8"))

hits = result["hits"]["hits"]
print("Total index documents:", result["hits"]["total"]["value"])
print("Sample documents:", len(hits))

fields = [
    "event.code",
    "event.action",
    "event.outcome",
    "event.provider",
    "winlog.channel",
    "winlog.event_data.SubjectUserName",
    "winlog.event_data.TargetUserName",
    "winlog.event_data.ProcessName",
    "winlog.event_data.LogonType",
    "winlog.event_data.IpAddress",
    "winlog.event_data.ScriptBlockText",
    "winlog.event_data.ReadOperation",
    "log.level"
]

def get_nested(data, path):
    for part in path.split("."):
        if not isinstance(data, dict):
            return None
        data = data.get(part)
    return data

print("\n===== FIELD POPULATION =====")

for field in fields:
    values = [
        get_nested(hit.get("_source", {}), field)
        for hit in hits
    ]
    populated = sum(
        1 for value in values
        if value is not None and str(value).strip() != ""
    )
    print(f"{field}: {populated}/{len(hits)} populated")

print("\n===== MOST COMMON EVENT CODES =====")
counter = Counter(
    str(get_nested(hit.get("_source", {}), "event.code"))
    for hit in hits
    if get_nested(hit.get("_source", {}), "event.code") is not None
)
for value, count in counter.most_common(15):
    print(value, ":", count)

print("\n===== MOST COMMON EVENT ACTIONS =====")
counter = Counter(
    str(get_nested(hit.get("_source", {}), "event.action"))
    for hit in hits
    if get_nested(hit.get("_source", {}), "event.action") is not None
)
for value, count in counter.most_common(15):
    print(value, ":", count)

print("\n===== MOST COMMON LOG LEVELS =====")
counter = Counter(
    str(get_nested(hit.get("_source", {}), "log.level"))
    for hit in hits
    if get_nested(hit.get("_source", {}), "log.level") is not None
)
for value, count in counter.most_common(10):
    print(value, ":", count)

