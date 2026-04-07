import pandas as pd
import joblib
import shap
import matplotlib.pyplot as plt
from lime.lime_tabular import LimeTabularExplainer
import base64

# -----------------------------
# CONFIG
# -----------------------------
MODEL_PATH = "disease_prediction_model.joblib"
TRAIN_PATH = "Training.csv"
TEST_PATH = "Testing.csv"
TARGET_COL = "prognosis"
REPORT_PATH = "explainability_report.html"

print("[INFO] Loading model and dataset...")
model = joblib.load(MODEL_PATH)
df_train = pd.read_csv(TRAIN_PATH)
df_test = pd.read_csv(TEST_PATH)

X_train = df_train.drop(TARGET_COL, axis=1)
y_train = df_train[TARGET_COL]
X_test = df_test.drop(TARGET_COL, axis=1)
y_test = df_test[TARGET_COL]

# -----------------------------
# SHAP global explanation
# -----------------------------
print("[INFO] Running SHAP...")
sample_size = min(50, len(X_test))
sample_X = X_test.sample(sample_size, random_state=42)

explainer = shap.TreeExplainer(model)
shap_values = explainer.shap_values(sample_X)

plt.figure()
shap.summary_plot(shap_values, sample_X, show=False)
plt.savefig("shap_summary.png", bbox_inches="tight")
plt.close()

# Encode SHAP image as base64
with open("shap_summary.png", "rb") as f:
    shap_b64 = base64.b64encode(f.read()).decode("utf-8")

# -----------------------------
# LIME local explanations
# -----------------------------
print("[INFO] Running LIME...")
lime_explainer = LimeTabularExplainer(
    training_data=X_train.values,
    feature_names=X_train.columns.tolist(),
    class_names=model.classes_.tolist(),
    mode="classification"
)

lime_sections = []
for i in range(min(5, len(X_test))):  # explain first 5 patients
    exp = lime_explainer.explain_instance(
        data_row=X_test.iloc[i].values,
        predict_fn=model.predict_proba
    )
    lime_html = exp.as_html()
    lime_sections.append(f"<h3>Patient {i}</h3>" + lime_html)

# -----------------------------
# Build HTML report
# -----------------------------
html_content = f"""
<html>
<head>
<title>Disease Prediction Explainability Report</title>
<meta charset="UTF-8">
<style>
body {{ font-family: Arial, sans-serif; margin: 20px; }}
h1 {{ color: #2c3e50; }}
h2 {{ color: #16a085; }}
h3 {{ color: #2980b9; }}
</style>
</head>
<body>
    <h1>Disease Prediction Explainability Report</h1>
    <h2>Global Feature Importance (SHAP)</h2>
    <img src="data:image/png;base64,{shap_b64}" alt="SHAP Summary" style="max-width:100%;border:1px solid #ccc"/>

    <h2>Local Explanations (LIME)</h2>
    {''.join(lime_sections)}
</body>
</html>
"""

with open(REPORT_PATH, "w", encoding="utf-8") as f:
    f.write(html_content)

print(f"[INFO] Combined explainability report saved to {REPORT_PATH}")
