import argparse
from pathlib import Path

import pandas as pd


def normalize_text(value):
    return str(value if pd.notna(value) else "").strip()


def to_yes_no(value):
    return "Yes" if bool(value) else "No"


def make_training_rows(df):
    required = ["scheme_name", "age", "income", "gender", "caste", "region", "occupation"]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    rows = df.copy()
    rows["age"] = pd.to_numeric(rows["age"], errors="coerce").fillna(30).clip(lower=1, upper=120).astype(int)
    rows["income"] = pd.to_numeric(rows["income"], errors="coerce").fillna(0).clip(lower=0).astype(int)

    for col in ["scheme_name", "gender", "caste", "region", "occupation"]:
        rows[col] = rows[col].map(normalize_text)

    if "state" in rows.columns:
        rows["state"] = rows["state"].map(normalize_text).replace({"": "Overall"})
    else:
        rows["state"] = "Overall"

    rows["district"] = "Overall"
    rows["disability"] = "No"
    rows["student_status"] = rows["occupation"].str.lower().eq("student").map(to_yes_no)
    rows["farmer_flag"] = rows["occupation"].str.lower().eq("farmer").map(to_yes_no)
    rows["widow_flag"] = "No"
    rows["senior_citizen"] = rows["age"].ge(60).map(to_yes_no)
    rows["eligible_schemes"] = rows["scheme_name"]

    rows["profile_id"] = [f"P{i:06d}" for i in range(1, len(rows) + 1)]
    cols = [
        "profile_id",
        "state",
        "district",
        "age",
        "income",
        "gender",
        "caste",
        "region",
        "occupation",
        "disability",
        "student_status",
        "farmer_flag",
        "widow_flag",
        "senior_citizen",
        "eligible_schemes",
    ]
    return rows[cols]


def main():
    parser = argparse.ArgumentParser(description="Build training_data_template-compatible CSV from scheme dataset.")
    parser.add_argument(
        "--input",
        default=str(Path(__file__).resolve().parent / "updated_data.csv"),
        help="Input CSV path",
    )
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent / "training_data_generated.csv"),
        help="Output CSV path",
    )
    parser.add_argument(
        "--merge-template",
        action="store_true",
        help="Append existing training_data_template.csv rows to output.",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    out_path = Path(args.out)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    df = pd.read_csv(input_path, encoding="utf-8", on_bad_lines="skip")
    out = make_training_rows(df)

    if args.merge_template:
        template_path = Path(__file__).resolve().parent / "training_data_template.csv"
        if template_path.exists():
            template_df = pd.read_csv(template_path, encoding="utf-8", on_bad_lines="skip")
            out = pd.concat([out, template_df], ignore_index=True)

    out = out.drop_duplicates()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    print(f"Generated rows: {len(out)}")
    print(f"Saved training-format CSV: {out_path}")


if __name__ == "__main__":
    main()
