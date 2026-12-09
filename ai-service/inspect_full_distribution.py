import json
import urllib.request
import urllib.error

url = "http://localhost:9200/smartlog-windows/_search"

fields = {
    "event_codes": "event.code.keyword",
    "event_actions": "event.action.keyword",
    "providers": "event.provider.keyword",
    "outcomes": "event.outcome.keyword",
    "channels": "winlog.channel.keyword",
    "log_levels": "log.level.keyword",
    "read_operations": "winlog.event_data.ReadOperation.keyword"
}

aggs = {}

for name, field in fields.items():
    aggs[name] = {
        "terms": {
            "field": field,
            "size": 50
        }
    }

payload = {
    "size": 0,
    "track_total_hits": True,
    "aggs": aggs
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

try:
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read().decode("utf-8"))

    print("===== COMPLETE INDEX =====")
    print("Documents:", result["hits"]["total"]["value"])

    for name in fields:
        print(f"\n===== {name.upper()} =====")

        buckets = result["aggregations"][name]["buckets"]

        for bucket in buckets:
            print(f'{bucket["key"]}: {bucket["doc_count"]}')

        print("Distinct values shown:", len(buckets))

except urllib.error.HTTPError as error:
    print("Elasticsearch HTTP error:", error.code)
    print(error.read().decode("utf-8"))

except Exception as error:
    print("Error:", str(error))
