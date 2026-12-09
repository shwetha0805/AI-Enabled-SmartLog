import json
import urllib.request

url = "http://localhost:9200/smartlog-windows/_mapping"

with urllib.request.urlopen(url, timeout=20) as response:
    mapping = json.loads(response.read().decode("utf-8"))

properties = mapping["smartlog-windows"]["mappings"]["properties"]

def show_fields(title, fields):
    print(f"\n===== {title} =====")
    if fields:
        for name in sorted(fields.keys()):
            print(name)
    else:
        print("No fields found")

show_fields("TOP-LEVEL FIELDS", properties)

event_fields = properties.get("event", {}).get("properties", {})
show_fields("EVENT FIELDS", event_fields)

winlog_fields = properties.get("winlog", {}).get("properties", {})
show_fields("WINLOG FIELDS", winlog_fields)

event_data = winlog_fields.get("event_data", {}).get("properties", {})

print("\n===== IMPORTANT EVENT DATA FIELDS =====")

required = [
    "SubjectUserName",
    "TargetUserName",
    "ProcessName",
    "LogonType",
    "IpAddress",
    "ScriptBlockText",
    "ReadOperation",
    "ObjectName",
    "ObjectType",
    "ReturnCode"
]

for field in required:
    status = "PRESENT" if field in event_data else "NOT FOUND"
    print(f"{field}: {status}")
