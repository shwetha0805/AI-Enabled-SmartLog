import pandas as pd

path = "ai-service/data/smartlog_minute_features.csv"
df = pd.read_csv(path)

# Find the timestamp column automatically
time_col = next(
    (c for c in df.columns if "timestamp" in c.lower() or "time" in c.lower()),
    None
)

if time_col is None:
    print("Could not identify timestamp column.")
    print("Available columns:", df.columns.tolist())
    raise SystemExit(1)

targets = [
    "2026-11-07T05:34",
    "2026-11-07T09:31",
    "2026-11-07T15:06"
]

print("Timestamp column:", time_col)

for target in targets:
    matches = df[df[time_col].astype(str).str.startswith(target)]

    print("\n" + "=" * 65)
    print("WINDOW:", target)
    print("=" * 65)

    if matches.empty:
        print("No matching window found.")
    else:
        print(matches.iloc[0].to_string())
