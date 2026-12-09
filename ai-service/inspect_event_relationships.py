import json
import urllib.request

url = "http://localhost:9200/smartlog-windows/_search"

event_codes = [
    "4907",
    "5379",
    "11926",
    "4624",
    "4672",
    "4104",
    "4625"
]

filters = {
    f"code_{code}": {
        "term": {"event.code.keyword": code}
    }
    for code in event_codes
}

payload = {
    "size": 0,
    "track_total_hits": True,
    "aggs": {
        "by_event_code": {
            "filters": {
                "filters": filters
            },
            "aggs": {
                "actions": {
                    "terms": {
                        "field": "event.action.keyword",
                        "size": 10
                    }
                },
                "log_levels": {
                    "terms": {
                        "field": "log.level.keyword",
                        "size": 10
                    }
                },
                "read_operations": {
                    "terms": {
                        "field": "winlog.event_data.ReadOperation.keyword",
                        "size": 10
                    }
                },
                "outcomes": {
                    "terms": {
                        "field": "event.outcome.keyword",
                        "size": 10
                    }
                }
            }
        }
    }
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

with urllib.request.urlopen(request, timeout=60) as response:
    result = json.loads(response.read().decode("utf-8"))

print("TOTAL DOCUMENTS:", result["hits"]["total"]["value"])

buckets = result["aggregations"]["by_event_code"]["buckets"]

for code in event_codes:
    data = buckets[f"code_{code}"]

    print(f"\n{'=' * 45}")
    print("EVENT CODE:", code)
    print("DOCUMENTS:", data["doc_count"])

    for name in ["actions", "log_levels", "read_operations", "outcomes"]:
        print(f"\n{name.upper()}:")

        for item in data[name]["buckets"]:
            print(f"  {item['key']}: {item['doc_count']}")

