import json
import urllib.request
from collections import Counter

BASE = "http://localhost:9200"
INDEX = "smartlog-windows"

def es_search(body):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}/{INDEX}/_search",
        data=data,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))

# Find event 4907 documents and inspect their timestamps.
body = {
    "size": 10,
    "track_total_hits": True,
    "query": {
        "term": {
            "event.code": "4907"
        }
    },
    "sort": [{"@timestamp": "asc"}],
    "_source": [
        "@timestamp",
        "event.code",
        "event.action",
        "event.provider",
        "winlog.record_id",
        "winlog.channel",
        "winlog.event_data",
        "message",
        "host.name",
        "agent.id"
    ],
    "aggs": {
        "daily_distribution": {
            "date_histogram": {
                "field": "@timestamp",
                "calendar_interval": "day"
            }
        },
        "minute_distribution": {
            "date_histogram": {
                "field": "@timestamp",
                "fixed_interval": "1m"
            }
        }
    }
}

result = es_search(body)

print("===== EVENT 4907 ORIGINAL DOCUMENTS =====")
print("Total matching documents:",
      result["hits"]["total"]["value"])

for hit in result["hits"]["hits"]:
    source = hit["_source"]
    print("\nDocument ID:", hit["_id"])
    print("Timestamp:", source.get("@timestamp"))
    print("Event:", source.get("event"))
    print("Winlog record ID:",
          source.get("winlog", {}).get("record_id"))
    print("Host:", source.get("host", {}).get("name"))
    print("Event data:",
          source.get("winlog", {}).get("event_data"))
    print("Message:", str(source.get("message", ""))[:500])

print("\n===== DAILY DISTRIBUTION =====")
for bucket in result["aggregations"]["daily_distribution"]["buckets"]:
    print(bucket["key_as_string"], bucket["doc_count"])

print("\n===== LARGEST MINUTE BURSTS =====")
minutes = result["aggregations"]["minute_distribution"]["buckets"]

for bucket in sorted(
    minutes, key=lambda x: x["doc_count"], reverse=True
)[:15]:
    print(bucket["key_as_string"], bucket["doc_count"])

print("\n===== INVESTIGATION COMPLETE =====")
