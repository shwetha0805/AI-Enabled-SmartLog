import joblib
from pathlib import Path

base = Path("ai-service/model")
model = joblib.load(base / "isolation_forest.joblib")
vectorizer = joblib.load(base / "vectorizer.joblib")

print("\n===== SAVED MODEL TRAINING DETAILS =====")
print("Model:", type(model).__name__)
print("Number of trees:", len(model.estimators_))
print("Samples used per tree:", model.max_samples_)
print("Maximum samples configured:", model.max_samples)
print("Input feature count:", model.n_features_in_)
print("Vectorizer feature count:", len(vectorizer.get_feature_names_out()))

print("\n===== FEATURE CHECK =====")
features = set(vectorizer.get_feature_names_out())

for code in ["4907", "5379", "4672", "4799", "4798", "5061", "5382"]:
    feature = "event_code=" + code
    print(feature, ":", "PRESENT" if feature in features else "MISSING")
