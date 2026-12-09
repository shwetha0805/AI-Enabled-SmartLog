import json
import urllib.request
from collections import Counter

url = "http://localhost:9200/smartlog-windows/_search"

payload = {
    "size": 1000,
    "track_total_hits": True,
    "sort": [{"@timestamp": "desc"}],
    "_source": [
        "event.code",
        "event.action",
        "event.provider",
        "event.outcome",
        "winlog.channel",
        "winlog.event_data.SubjectUserName",
        "winlog.event_data.ReadOperation",
        "log.level"
    ],
    "query": {"match_all": {}}
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
    method="POST"
)

with urllib.request.urlopen(request, timeout=60) as response:
    result = json.loads(response.read().decode())

print("ACTUAL INDEX DOCUMENT COUNT:", result["hits"]["total"]["value"])

hits = result["hits"]["hits"]

fields = [
    "event.code",
    "event.action",
    "event.provider",
    "event.outcome",
    "winlog.channel",
    "winlog.event_data.SubjectUserName",
    "winlog.event_data.ReadOperation",
    "log.level"
]

def get_value(data, path):
    for part in path.split("."):
        if not isinstance(data, dict):
            return None
        data = data.get(part)
    return data

for field in fields:
    values = Counter()

    for hit in hits:
        value = get_value(hit["_source"], field)

        if value is not None and str(value).strip():
            values[str(value)] += 1

    print(f"\n===== {field} =====")

    for value, count in values.most_common(15):
        print(f"{value}: {count}")

