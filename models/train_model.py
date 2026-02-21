import os
import re
import warnings
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, top_k_accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SOURCE_DATA_PATH = os.path.join(CURRENT_DIR, "updated_data.csv")
MODEL_PATH = os.path.join(CURRENT_DIR, "scheme_model.pkl")
ENCODERS_PATH = os.path.join(CURRENT_DIR, "encoders.pkl")
UPDATED_DATA_PATH = os.path.join(CURRENT_DIR, "updated_data.csv")

FEATURE_COLUMNS = ["age", "gender_enc", "income", "caste_enc", "region_enc", "occupation_enc"]
CATEGORICAL_COLUMNS = ["gender", "caste", "region", "occupation"]
TARGET_COLUMN = "scheme_name"
GROUP_COLUMN = "scheme_group"
STATE_COLUMN = "state"

INDIAN_STATES_UT = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands",
    "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir",
    "Ladakh", "Lakshadweep", "Puducherry",
]


def normalize_text(value):
    return str(value if pd.notna(value) else "").strip()


def normalize_category(value):
    text = normalize_text(value).lower()
    if not text:
        return "unknown"
    return " ".join(text.split())


def build_scheme_group(rows):
    if "schemecategory" in rows.columns:
        category = rows["schemecategory"].map(normalize_text).str.split(",").str[0].str.strip()
    else:
        category = pd.Series([""] * len(rows), index=rows.index)

    fallback = rows["scheme_name"].map(normalize_text).str.split(":").str[0].str.strip()
    group = category.where(category != "", fallback)
    group = group.map(normalize_category)
    group = group.replace({"": "unknown"})
    return group


def infer_state_from_text(text):
    value = normalize_text(text)
    if not value:
        return ""
    for state in INDIAN_STATES_UT:
        if re.search(rf"\b{re.escape(state)}\b", value, flags=re.IGNORECASE):
            return state
    return ""


def build_state_column(rows):
    def text_series(column):
        if column in rows.columns:
            return rows[column].fillna("").astype(str)
        return pd.Series([""] * len(rows), index=rows.index)

    state_series = pd.Series([""] * len(rows), index=rows.index)
    if STATE_COLUMN in rows.columns:
        state_series = rows[STATE_COLUMN].map(normalize_text)

    if "state_name" in rows.columns:
        candidate = rows["state_name"].map(normalize_text)
        state_series = state_series.where(state_series != "", candidate)

    combined_text = text_series("scheme_name") + " " + text_series("details") + " " + text_series("eligibility")
    inferred = combined_text.map(infer_state_from_text)
    state_series = state_series.where(state_series != "", inferred)
    return state_series.replace({"": "Overall"})


def add_engineered_features(rows):
    rows = rows.copy()
    rows["age_bucket"] = pd.cut(
        rows["age"],
        bins=[0, 18, 25, 35, 45, 60, 120],
        labels=["0_18", "19_25", "26_35", "36_45", "46_60", "60_plus"],
        include_lowest=True,
    ).astype(str)
    rows["income_log"] = np.log1p(np.clip(rows["income"], a_min=0, a_max=None))
    rows["income_bucket"] = pd.qcut(
        rows["income"].rank(method="first"),
        q=5,
        labels=["inc_q1", "inc_q2", "inc_q3", "inc_q4", "inc_q5"],
    ).astype(str)
    return rows


def load_data(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Dataset not found: {path}")
    frame = pd.read_csv(path, encoding="utf-8", on_bad_lines="skip")
    frame.columns = [normalize_text(col).lower().replace(" ", "_") for col in frame.columns]
    if "unnamed:_9" in frame.columns:
        frame = frame.drop(columns=["unnamed:_9"])
    return frame


def prepare_data(frame):
    required = ["scheme_name", "age", "income", "gender", "caste", "region", "occupation"]
    missing = [col for col in required if col not in frame.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    rows = frame.copy()
    rows["age"] = pd.to_numeric(rows["age"], errors="coerce")
    rows["income"] = pd.to_numeric(rows["income"], errors="coerce")
    rows["age"] = rows["age"].fillna(rows["age"].median())
    rows["income"] = rows["income"].fillna(rows["income"].median())

    for col in ["scheme_name", "gender", "caste", "region", "occupation", "slug"]:
        if col in rows.columns:
            rows[col] = rows[col].map(normalize_text)

    rows = rows[
        (rows["scheme_name"] != "")
        & (rows["gender"] != "")
        & (rows["caste"] != "")
        & (rows["region"] != "")
        & (rows["occupation"] != "")
    ].copy()
    rows = rows.drop_duplicates(subset=["scheme_name", "age", "income", "gender", "caste", "region", "occupation"])

    rows[GROUP_COLUMN] = build_scheme_group(rows)
    rows[STATE_COLUMN] = build_state_column(rows)
    rows = add_engineered_features(rows)

    encoders = {}
    encoded_categorical = CATEGORICAL_COLUMNS + ["age_bucket", "income_bucket", GROUP_COLUMN, STATE_COLUMN]
    for col in encoded_categorical:
        encoder = LabelEncoder()
        rows[f"{col}_enc"] = encoder.fit_transform(rows[col])
        encoders[col] = encoder

    scheme_encoder = LabelEncoder()
    rows["scheme_name_enc"] = scheme_encoder.fit_transform(rows[TARGET_COLUMN])
    encoders["scheme_name"] = scheme_encoder

    feature_columns = [
        "age",
        "income",
        "income_log",
        "gender_enc",
        "caste_enc",
        "region_enc",
        "occupation_enc",
        "state_enc",
        "age_bucket_enc",
        "income_bucket_enc",
    ]

    encoders["_meta"] = {
        "target_col": GROUP_COLUMN,
        "target_enc_col": f"{GROUP_COLUMN}_enc",
        "feature_columns": feature_columns,
    }

    return rows, encoders


def train_and_evaluate(rows, encoders):
    meta = encoders.get("_meta", {})
    target_enc_col = meta.get("target_enc_col", "scheme_name_enc")
    feature_columns = meta.get("feature_columns", FEATURE_COLUMNS)

    x = rows[feature_columns].astype(float).values
    y = rows[target_enc_col].astype(int).values
    total_classes = int(rows[target_enc_col].nunique())

    min_class_count = rows[target_enc_col].value_counts().min()
    stratify = y if min_class_count >= 2 else None

    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, random_state=42, stratify=stratify
    )

    model = RandomForestClassifier(
        n_estimators=300,
        random_state=42,
        class_weight="balanced_subsample",
        n_jobs=-1,
    )
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="The number of unique classes is greater than 50% of the number of samples.*",
        )
        model.fit(x_train, y_train)

    y_pred = model.predict(x_test)
    y_prob_raw = model.predict_proba(x_test)
    y_prob = np.zeros((len(y_test), total_classes), dtype=float)
    y_prob[:, model.classes_.astype(int)] = y_prob_raw
    all_labels = np.arange(total_classes)
    top1 = accuracy_score(y_test, y_pred)
    topk_k = min(5, total_classes)
    topk = top_k_accuracy_score(y_test, y_prob, k=topk_k, labels=all_labels)

    print(f"Train rows: {len(x_train)}")
    print(f"Test rows: {len(x_test)}")
    print(f"Overall Accuracy: {top1 * 100:.2f}%")
    print(f"Top-1 Accuracy: {top1 * 100:.2f}%")
    print(f"Top-{topk_k} Accuracy: {topk * 100:.2f}%")
    print(
        "Note: Model now predicts broad scheme groups for better generalization. Final scheme ranking is handled in app using model score + cosine similarity."
    )

    return model


def main():
    print("Loading dataset...")
    rows = load_data(SOURCE_DATA_PATH)
    print(f"Rows loaded: {len(rows)}")

    print("Preparing features and labels...")
    rows, encoders = prepare_data(rows)
    print(f"Rows after cleaning: {len(rows)}")
    print(f"Unique schemes: {rows['scheme_name_enc'].nunique()}")
    print(f"Unique groups: {rows['scheme_group_enc'].nunique()}")

    print("Training Random Forest model...")
    model = train_and_evaluate(rows, encoders)

    print("Saving artifacts...")
    joblib.dump(model, MODEL_PATH)
    joblib.dump(encoders, ENCODERS_PATH)
    rows.to_csv(UPDATED_DATA_PATH, index=False)

    print(f"Saved model: {MODEL_PATH}")
    print(f"Saved encoders: {ENCODERS_PATH}")
    print(f"Saved updated data: {UPDATED_DATA_PATH}")


if __name__ == "__main__":
    main()
