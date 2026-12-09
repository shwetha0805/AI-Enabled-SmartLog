import json
import urllib.request

url = "http://localhost:9200/smartlog-windows/_search"

payload = {
    "size": 0,
    "track_total_hits": True,
    "query": {
        "term": {"event.code": "4907"}
    },
    "aggs": {
        "processes": {
            "terms": {
                "field": "winlog.event_data.ProcessName.keyword",
                "size": 20
            }
        },
        "object_types": {
            "terms": {
                "field": "winlog.event_data.ObjectType.keyword",
                "size": 10
            }
        },
        "subjects": {
            "terms": {
                "field": "winlog.event_data.SubjectUserSid.keyword",
                "size": 10
            }
        },
        "record_ids": {
            "stats": {"field": "winlog.record_id"}
        },
        "timestamps": {
            "stats": {"field": "@timestamp"}
        }
    }
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)

with urllib.request.urlopen(request, timeout=60) as response:
    result = json.loads(response.read().decode("utf-8"))

print("===== EVENT 4907 VERIFICATION =====")
print("Total:", result["hits"]["total"]["value"])

for name in ["processes", "object_types", "subjects"]:
    print(f"\n===== {name.upper()} =====")
    for bucket in result["aggregations"][name]["buckets"]:
        print(bucket["key"], ":", bucket["doc_count"])

print("\n===== RECORD ID STATISTICS =====")
print(result["aggregations"]["record_ids"])

print("\n===== TIMESTAMP STATISTICS =====")
print(result["aggregations"]["timestamps"])
