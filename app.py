from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
import json
import os
import joblib
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone
from pymongo import MongoClient
import re
from sklearn.metrics.pairwise import cosine_similarity
from urllib.parse import quote
from urllib.request import Request, urlopen
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
SIGNUPS_FILE = DATA_DIR / "user_signups.jsonl"
USERS_FILE = DATA_DIR / "users.json"

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")

mongo_uri = os.getenv("MONGO_URI", "").strip()
db = None
if mongo_uri:
    try:
        mongo_client = MongoClient(mongo_uri, serverSelectionTimeoutMS=3000)
        mongo_client.admin.command("ping")
        db = mongo_client["govscheme"]
    except Exception:
        db = None
translator = None
translation_cache = {}
URL_PATTERN = re.compile(r"https?://[^\s\"'<>]+", flags=re.IGNORECASE)
OFFICIAL_LINK_MAP = {}
DEFAULT_OFFICIAL_PORTAL = "https://dst.gov.in"
OFFICIAL_LINK_SOURCES = [
    BASE_DIR / "models" / "scheme_official_links.csv",
    Path("/Users/sairishika/Downloads/All_Schemes_Official_Specific_Links_Extracted.csv"),
    Path("/Users/sairishika/Downloads/Central_Government_Schemes_Official_Portals.csv"),
    Path("/Users/sairishika/Downloads/Central_Scheme_Specific_Official_Links.csv"),
    Path("/Users/sairishika/Downloads/All_3000_Schemes_Specific_Official_Links.csv"),
]
SCHEME_PORTAL_OVERRIDES = [
    (["pm", "kisan"], "https://pmkisan.gov.in/"),
    (["pradhan", "mantri", "kisan"], "https://pmkisan.gov.in/"),
    (["pmay", "urban"], "https://pmay-urban.gov.in/"),
    (["pradhan", "mantri", "awas", "urban"], "https://pmay-urban.gov.in/"),
    (["pmay", "gramin"], "https://pmayg.nic.in/"),
    (["pradhan", "mantri", "awas", "gramin"], "https://pmayg.nic.in/"),
    (["eshram"], "https://eshram.gov.in/"),
    (["e-shram"], "https://eshram.gov.in/"),
    (["dbt"], "https://dbtbharat.gov.in/central-scheme/list"),
    (["direct", "benefit", "transfer"], "https://dbtbharat.gov.in/central-scheme/list"),
]

SCHEME_CONTENT_OVERRIDES = {
    "ag": {
        "hi": {
            "benefits": [
                "बार काउंसिल में नामांकन कर चुके विधि स्नातकों को प्रति वर्ष ₹12000 की सहायता राशि दी जाएगी",
                "यह सहायता राशि लगातार 3 वर्षों तक दी जाएगी",
            ],
            "process": [
                "पिछड़ा समुदाय विकास विभाग के निदेशक मीडिया (प्रेस विज्ञप्ति) के माध्यम से व्यापक प्रचार करके पात्र उम्मीदवारों से आवेदन आमंत्रित कर सकते हैं",
                "विधिवत भरा हुआ आवेदन पत्र और सभी आवश्यक दस्तावेज निम्न पते पर जमा करें: तिरुवनंतपुरम से एर्नाकुलम तक के आवेदक - क्षेत्रीय उप निदेशक, पिछड़ा वर्ग विकास विभाग, सिविल स्टेशन, द्वितीय तल, कक्कनाड, एर्नाकुलम - 682030, केरल",
                "त्रिशूर से कासरगोड तक के आवेदक - क्षेत्रीय उप निदेशक, पिछड़ा वर्ग विकास विभाग, सिविल स्टेशन, कोझिकोड - 673020, केरल",
            ],
            "documents": [
                "पहचान प्रमाण की प्रति",
                "आधार कार्ड की प्रति",
                "आवेदक का फोटो",
                "राशन कार्ड की प्रति",
                "जाति प्रमाण पत्र",
                "आय प्रमाण पत्र",
                "निवास प्रमाण",
                "दिव्यांगता प्रमाण पत्र (यदि लागू हो)",
                "नामांकन प्रमाण पत्र",
                "वरिष्ठ अधिवक्ता से प्रमाण पत्र",
                "बैंक पासबुक की प्रति",
                "अन्य दस्तावेज (यदि आवश्यक हो)",
            ],
        }
    }
}

SCHEME_NAME_TOKEN_MAP = {
    "hi": {
        "scheme": "योजना",
        "for": "के लिए",
        "of": "का",
        "and": "और",
        "education": "शिक्षा",
        "class": "कक्षा",
        "to": "से",
        "grant": "अनुदान",
        "assistance": "सहायता",
        "scholarship": "छात्रवृत्ति",
        "award": "पुरस्कार",
        "training": "प्रशिक्षण",
        "welfare": "कल्याण",
        "support": "समर्थन",
        "pension": "पेंशन",
        "loan": "ऋण",
        "fund": "निधि",
    },
    "te": {
        "scheme": "పథకం",
        "for": "కోసం",
        "of": "యొక్క",
        "and": "మరియు",
        "education": "విద్య",
        "class": "తరగతి",
        "to": "కు",
        "grant": "గ్రాంట్",
        "assistance": "సహాయం",
        "scholarship": "విద్యావేతనం",
        "award": "పురస్కారం",
        "training": "శిక్షణ",
        "welfare": "సంక్షేమం",
        "support": "మద్దతు",
        "pension": "పెన్షన్",
        "loan": "ఋణం",
        "fund": "నిధి",
    },
}


DEFAULT_FEATURE_COLUMNS = ["age", "gender_enc", "income", "caste_enc", "region_enc", "occupation_enc"]
STATE_COLUMN = "state"
OVERALL_STATE = "Overall"
INDIAN_STATES_UT = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands",
    "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir",
    "Ladakh", "Lakshadweep", "Puducherry",
]


def load_assets():
    model = joblib.load(MODELS_DIR / "scheme_model.pkl")
    encoders = joblib.load(MODELS_DIR / "encoders.pkl")
    data = pd.read_csv(MODELS_DIR / "updated_data.csv")
    data = ensure_state_column(data)
    return model, encoders, data

model, encoders, schemes_data = None, None, pd.DataFrame()


def ensure_model_assets():
    global model, encoders, schemes_data
    if model is not None and encoders is not None and not schemes_data.empty:
        return
    try:
        model, encoders, schemes_data = load_assets()
    except Exception as exc:
        raise RuntimeError(
            "Model assets are missing. Run: backend/venv/bin/python models/train_model.py"
        ) from exc


def normalize_text(value):
    return str(value if pd.notna(value) else "").strip()


def infer_state_from_text(text):
    value = normalize_text(text)
    if not value:
        return ""
    for state in INDIAN_STATES_UT:
        if re.search(rf"\b{re.escape(state)}\b", value, flags=re.IGNORECASE):
            return state
    return ""


def ensure_state_column(data):
    rows = data.copy()
    if STATE_COLUMN in rows.columns:
        rows[STATE_COLUMN] = rows[STATE_COLUMN].map(normalize_text)
    else:
        rows[STATE_COLUMN] = ""

    combined = (
        rows.get("scheme_name", pd.Series([""] * len(rows), index=rows.index)).fillna("").astype(str)
        + " "
        + rows.get("details", pd.Series([""] * len(rows), index=rows.index)).fillna("").astype(str)
        + " "
        + rows.get("eligibility", pd.Series([""] * len(rows), index=rows.index)).fillna("").astype(str)
    )
    inferred = combined.map(infer_state_from_text)
    rows[STATE_COLUMN] = rows[STATE_COLUMN].where(rows[STATE_COLUMN] != "", inferred)
    rows[STATE_COLUMN] = rows[STATE_COLUMN].replace({"": OVERALL_STATE})
    return rows


def get_state_options():
    return [OVERALL_STATE] + INDIAN_STATES_UT


try:
    model, encoders, schemes_data = load_assets()
except Exception:
    model, encoders, schemes_data = None, None, pd.DataFrame()


def current_user():
    return session.get("user")


def ensure_signup_store():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SIGNUPS_FILE.exists():
        SIGNUPS_FILE.touch()


def ensure_user_store():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not USERS_FILE.exists():
        USERS_FILE.write_text("[]", encoding="utf-8")


def load_local_users():
    ensure_user_store()
    try:
        users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
        return users if isinstance(users, list) else []
    except Exception:
        return []


def save_local_users(users):
    ensure_user_store()
    USERS_FILE.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")


def find_user_by_email(email):
    if db is not None:
        return db.users.find_one({"email": email})
    for user in load_local_users():
        if str(user.get("email", "")).lower() == email:
            return user
    return None


def create_user(name, email, password_hash):
    if db is not None:
        db.users.insert_one({"name": name, "email": email, "password": password_hash})
        return
    users = load_local_users()
    users.append({"name": name, "email": email, "password": password_hash})
    save_local_users(users)


def delete_user(email):
    if db is not None:
        db.users.delete_one({"email": email})
        return
    users = [u for u in load_local_users() if str(u.get("email", "")).lower() != email]
    save_local_users(users)


def persist_signup_to_file(name, email):
    ensure_signup_store()
    payload = {
        "name": name,
        "email": email,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    with SIGNUPS_FILE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def require_login():
    if "user" not in session:
        return redirect(url_for("login"))
    return None


def encode_user_input(form_data):
    age = int(form_data["age"])
    income = int(form_data["income"])
    selected_state = str(form_data.get("state", OVERALL_STATE)).strip() or OVERALL_STATE

    def safe_encode(field, value):
        encoder = encoders.get(field)
        if encoder is None:
            return 0
        classes = [str(item) for item in encoder.classes_]
        normalized_lookup = {item.strip().lower(): item for item in classes}
        normalized_value = str(value).strip().lower()

        matched = normalized_lookup.get(normalized_value)
        if matched is not None:
            return int(encoder.transform([matched])[0])

        # Fallback to first learned class to avoid runtime failure.
        return int(encoder.transform([classes[0]])[0])

    gender_enc = safe_encode("gender", form_data["gender"])
    caste_enc = safe_encode("caste", form_data["caste"])
    region_enc = safe_encode("region", form_data["region"])
    occupation_enc = safe_encode("occupation", form_data["occupation"])
    state_enc = safe_encode(STATE_COLUMN, selected_state)
    income_log = float(np.log1p(max(income, 0)))

    def safe_bucket_encode(field, value, fallback="0_18"):
        encoder = encoders.get(field)
        if encoder is None:
            return 0
        classes = [str(item) for item in encoder.classes_]
        if value in classes:
            return int(encoder.transform([value])[0])
        pick = classes[0] if classes else fallback
        return int(encoder.transform([pick])[0]) if classes else 0

    if age <= 18:
        age_bucket = "0_18"
    elif age <= 25:
        age_bucket = "19_25"
    elif age <= 35:
        age_bucket = "26_35"
    elif age <= 45:
        age_bucket = "36_45"
    elif age <= 60:
        age_bucket = "46_60"
    else:
        age_bucket = "60_plus"

    if income <= 150000:
        income_bucket = "inc_q1"
    elif income <= 350000:
        income_bucket = "inc_q2"
    elif income <= 600000:
        income_bucket = "inc_q3"
    elif income <= 1000000:
        income_bucket = "inc_q4"
    else:
        income_bucket = "inc_q5"

    age_bucket_enc = safe_bucket_encode("age_bucket", age_bucket)
    income_bucket_enc = safe_bucket_encode("income_bucket", income_bucket)

    feature_map = {
        "age": float(age),
        "income": float(income),
        "income_log": income_log,
        "gender_enc": float(gender_enc),
        "caste_enc": float(caste_enc),
        "region_enc": float(region_enc),
        "occupation_enc": float(occupation_enc),
        "state_enc": float(state_enc),
        "age_bucket_enc": float(age_bucket_enc),
        "income_bucket_enc": float(income_bucket_enc),
    }

    feature_columns = encoders.get("_meta", {}).get("feature_columns", DEFAULT_FEATURE_COLUMNS)
    vector = [float(feature_map.get(col, 0.0)) for col in feature_columns]
    return np.array([vector], dtype=float)


def rank_schemes(user_vector, selected_state=OVERALL_STATE):
    rows = schemes_data.copy()
    if selected_state and selected_state != OVERALL_STATE and STATE_COLUMN in rows.columns:
        # Show selected-state schemes plus pan-India schemes tagged as Overall.
        rows = rows[rows[STATE_COLUMN].isin([selected_state, OVERALL_STATE])].copy()

    if rows.empty:
        return rows

    feature_columns = encoders.get("_meta", {}).get("feature_columns", DEFAULT_FEATURE_COLUMNS)
    for col in feature_columns:
        if col not in rows.columns:
            rows[col] = 0.0
    feature_matrix = rows[feature_columns].astype(float).values
    cosine_scores = cosine_similarity(user_vector, feature_matrix)[0]
    cosine_scores = np.maximum(cosine_scores, 0) * 100

    probs = model.predict_proba(user_vector)[0]
    class_prob = {int(cls): float(prob) for cls, prob in zip(model.classes_, probs)}
    target_enc_col = encoders.get("_meta", {}).get("target_enc_col", "scheme_name_enc")
    if target_enc_col not in rows.columns:
        target_enc_col = "scheme_name_enc"
    rf_scores = rows[target_enc_col].map(lambda c: class_prob.get(int(c), 0.0)).astype(float) * 100

    rows["rf_score"] = rf_scores.round(2)
    rows["cosine_score"] = cosine_scores.round(2)
    rows["match_score"] = ((0.65 * rows["rf_score"]) + (0.35 * rows["cosine_score"]))
    rows["match_score"] = rows["match_score"].round(2)

    rows = rows.sort_values("match_score", ascending=False).head(8)
    return rows


def split_to_points(text):
    value = str(text or "").replace("\r", " ").replace("\n", " ").strip()
    if not value:
        return ["Not available"]

    # Break long paragraphs into readable points.
    value = re.sub(r"(?i)\bstep\s*\d+\s*[:.-]?", ". ", value)
    chunks = re.split(r"[.;]\s+|[•]\s*", value)
    points = []
    for chunk in chunks:
        cleaned = chunk.strip(" -\t")
        if len(cleaned) < 3:
            continue
        points.append(cleaned)

    if not points:
        points = [value]

    return points[:14]


def normalize_url(url):
    value = str(url or "").strip()
    if not value:
        return ""
    return value.rstrip(".,);]}>")


def is_myscheme_url(url):
    return "myscheme.gov.in" in str(url or "").lower()


def normalize_scheme_key(name):
    value = normalize_text(name).lower()
    value = re.sub(r"[^a-z0-9]+", " ", value).strip()
    return re.sub(r"\s+", " ", value)


def extract_urls(value):
    text = str(value or "")
    return [normalize_url(item) for item in URL_PATTERN.findall(text)]


def score_direct_url(url):
    link = str(url or "").lower()
    if not link:
        return -1
    score = 0
    if "gov.in" in link:
        score += 5
    if ".nic.in" in link:
        score += 3
    if "https://" in link:
        score += 1
    return score


def is_http_url(url):
    value = str(url or "").strip().lower()
    return value.startswith("http://") or value.startswith("https://")


def choose_better_url(existing, candidate):
    if not existing:
        return candidate
    ex_score = score_direct_url(existing) + (0 if is_myscheme_url(existing) else 10)
    cand_score = score_direct_url(candidate) + (0 if is_myscheme_url(candidate) else 10)
    return candidate if cand_score > ex_score else existing


def load_official_link_map():
    links = {}
    candidate_name_cols = {"scheme_name", "Scheme Name", "scheme", "name"}
    candidate_link_cols = {
        "Official_Specific_Link",
        "Official Portal Link",
        "Official Scheme Link",
        "official_link",
        "link",
        "url",
    }

    for source_path in OFFICIAL_LINK_SOURCES:
        if not source_path.exists():
            continue
        try:
            df = pd.read_csv(source_path, encoding="utf-8", on_bad_lines="skip")
        except Exception:
            continue
        if df.empty:
            continue

        name_col = next((col for col in df.columns if col in candidate_name_cols), None)
        link_col = next((col for col in df.columns if col in candidate_link_cols), None)
        if not name_col or not link_col:
            continue

        for _, row in df[[name_col, link_col]].dropna().iterrows():
            name = normalize_scheme_key(row.get(name_col, ""))
            url = normalize_url(row.get(link_col, ""))
            if not name or not is_http_url(url) or is_myscheme_url(url):
                continue
            links[name] = choose_better_url(links.get(name, ""), url)

    return links


def resolve_official_link(row):
    global OFFICIAL_LINK_MAP
    if not OFFICIAL_LINK_MAP:
        OFFICIAL_LINK_MAP = load_official_link_map()

    scheme_name = normalize_text(row.get("scheme_name", "")).lower()
    scheme_key = normalize_scheme_key(scheme_name)
    csv_link = OFFICIAL_LINK_MAP.get(scheme_key, "")
    if csv_link and not is_myscheme_url(csv_link):
        return csv_link

    for keywords, portal_url in SCHEME_PORTAL_OVERRIDES:
        if all(keyword in scheme_name for keyword in keywords):
            return portal_url

    source_fields = ["official_link", "details", "eligibility", "application", "benefits", "documents"]
    candidates = []
    for field in source_fields:
        candidates.extend(extract_urls(row.get(field, "")))

    direct_urls = [url for url in candidates if url and not is_myscheme_url(url)]
    if direct_urls:
        direct_urls = sorted(set(direct_urls), key=score_direct_url, reverse=True)
        return direct_urls[0]

    fallback = normalize_url(row.get("official_link", ""))
    if fallback and not is_myscheme_url(fallback):
        return fallback
    return DEFAULT_OFFICIAL_PORTAL


def translate_points(points, lang):
    if lang == "en" or not points:
        return points

    return [translate_text_value(str(point), lang) for point in points]


def translate_text_value(text, lang):
    if lang == "en":
        return text

    fallback_map = {
        "hi": {"Not available": "उपलब्ध नहीं"},
        "te": {"Not available": "లభ్యం లేదు"},
    }

    cache_key = (lang, text)
    cached = translation_cache.get(cache_key)
    if cached is not None:
        return cached

    value = None
    if translator:
        try:
            translated = translator.translate(text, dest=lang)
            value = translated.text if hasattr(translated, "text") else None
        except Exception:
            value = None

    if not is_valid_translation(value, text, lang):
        value = translate_via_public_api(text, lang)

    if not is_valid_translation(value, text, lang):
        value = fallback_map.get(lang, {}).get(text, text)

    # Cache only when the output is materially translated.
    if value != text or text == "Not available":
        translation_cache[cache_key] = value
    return value


def translate_scheme_name(text, lang):
    translated = translate_text_value(text, lang)
    if translated != text:
        return translated
    return apply_scheme_name_token_fallback(text, lang)


def apply_scheme_name_token_fallback(text, lang):
    token_map = SCHEME_NAME_TOKEN_MAP.get(lang, {})
    if not token_map:
        return text

    output = text
    for source, target in token_map.items():
        output = re.sub(rf"\b{re.escape(source)}\b", target, output, flags=re.IGNORECASE)
    return output


def get_scheme_content_override(slug, lang):
    scheme_data = SCHEME_CONTENT_OVERRIDES.get(slug, {})
    override = scheme_data.get(lang)
    if not override:
        return None
    return {
        "benefits": override.get("benefits", []),
        "process": override.get("process", []),
        "documents": override.get("documents", []),
    }


def translate_via_public_api(text, lang):
    try:
        translated_chunks = []
        chunks = split_translation_chunks(text, 450)
        if not chunks:
            return None

        for chunk_text in chunks:
            chunk_value = translate_chunk_via_public_api(chunk_text, lang)
            if not chunk_value:
                return None
            translated_chunks.append(chunk_value)

        value = " ".join(piece.strip() for piece in translated_chunks if piece and piece.strip()).strip()
        return value or None
    except Exception:
        return None


def translate_chunk_via_public_api(text, lang):
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl=auto&tl={quote(lang)}&dt=t&q={quote(text)}"
        )
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        if not isinstance(payload, list) or not payload or not isinstance(payload[0], list):
            return None

        parts = []
        for chunk in payload[0]:
            if isinstance(chunk, list) and chunk and isinstance(chunk[0], str):
                parts.append(chunk[0])
        return "".join(parts).strip() or None
    except Exception:
        return None


def split_translation_chunks(text, max_len):
    source = str(text or "").strip()
    if not source:
        return []

    if len(source) <= max_len:
        return [source]

    pieces = []
    current = []
    current_len = 0
    tokens = re.split(r"(?<=[.!?])\s+", source)
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        # Long token fallback.
        if len(token) > max_len:
            if current:
                pieces.append(" ".join(current).strip())
                current = []
                current_len = 0
            start = 0
            while start < len(token):
                pieces.append(token[start:start + max_len].strip())
                start += max_len
            continue

        projected = current_len + len(token) + (1 if current else 0)
        if projected > max_len and current:
            pieces.append(" ".join(current).strip())
            current = [token]
            current_len = len(token)
        else:
            current.append(token)
            current_len = projected

    if current:
        pieces.append(" ".join(current).strip())
    return pieces


def is_valid_translation(translated, original, lang):
    if not translated:
        return False

    translated_text = str(translated).strip()
    original_text = str(original).strip()
    if not translated_text:
        return False
    if translated_text == original_text:
        return False

    script_patterns = {
        "hi": r"[\u0900-\u097F]",
        "te": r"[\u0C00-\u0C7F]",
    }
    pattern = script_patterns.get(lang)
    if not pattern:
        return True

    return re.search(pattern, translated_text) is not None


@app.context_processor
def inject_globals():
    return {"logged_in_user": current_user()}


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if find_user_by_email(email):
            flash("Email already registered. Please login.", "error")
            return redirect(url_for("login"))

        hashed_password = generate_password_hash(password)
        create_user(name, email, hashed_password)
        try:
            persist_signup_to_file(name, email)
        except Exception:
            # Roll back Mongo write if local file persistence fails.
            delete_user(email)
            flash("Signup failed while storing user data. Please try again.", "error")
            return redirect(url_for("signup"))

        flash("Signup successful. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        user = find_user_by_email(email)
        if not user or not check_password_hash(user["password"], password):
            flash("Invalid email or password.", "error")
            return redirect(url_for("login"))

        session["user"] = {
            "name": user["name"],
            "email": user["email"],
        }
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    auth_redirect = require_login()
    if auth_redirect:
        return auth_redirect

    if request.method == "POST":
        try:
            ensure_model_assets()
            selected_state = str(request.form.get("state", OVERALL_STATE)).strip() or OVERALL_STATE
            user_vector = encode_user_input(request.form)
            ranked = rank_schemes(user_vector, selected_state=selected_state)
            if ranked.empty:
                flash(f"No schemes found for {selected_state}. Try Overall.", "error")
                return redirect(url_for("dashboard"))
            return render_template("results.html", results=ranked.to_dict(orient="records"))
        except Exception as exc:
            flash(f"Unable to generate recommendations: {exc}", "error")
            return redirect(url_for("dashboard"))

    return render_template("dashboard.html", states=get_state_options())


@app.route("/scheme/<slug>")
def scheme_details(slug):
    try:
        ensure_model_assets()
        row = schemes_data[schemes_data["slug"] == slug].iloc[0].to_dict()
        row["official_link"] = resolve_official_link(row)
        row["benefits_points"] = split_to_points(row.get("benefits", ""))
        row["application_points"] = split_to_points(row.get("application", ""))
        row["documents_points"] = split_to_points(row.get("documents", ""))
        return render_template("scheme_details.html", scheme=row)
    except Exception:
        flash("Scheme details are not available.", "error")
        return redirect(url_for("dashboard"))


@app.route("/api/scheme/<slug>/content")
def scheme_content_api(slug):
    try:
        ensure_model_assets()
        lang = request.args.get("lang", "en").lower()
        if lang not in {"en", "hi", "te"}:
            lang = "en"

        row = schemes_data[schemes_data["slug"] == slug].iloc[0].to_dict()
        benefits = split_to_points(row.get("benefits", ""))
        process = split_to_points(row.get("application", ""))
        documents = split_to_points(row.get("documents", ""))

        override = get_scheme_content_override(slug, lang)
        if override is not None:
            override["scheme_name"] = translate_scheme_name(str(row.get("scheme_name", "")), lang)
            return jsonify(override)

        return jsonify(
            {
                "scheme_name": translate_scheme_name(str(row.get("scheme_name", "")), lang),
                "benefits": translate_points(benefits, lang),
                "process": translate_points(process, lang),
                "documents": translate_points(documents, lang),
            }
        )
    except Exception:
        return jsonify({"error": "Scheme content unavailable"}), 404


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("home"))


@app.route("/api/schemes/names")
def scheme_names_api():
    try:
        ensure_model_assets()
        lang = request.args.get("lang", "en").lower()
        if lang not in {"en", "hi", "te"}:
            lang = "en"

        slugs_raw = request.args.get("slugs", "")
        requested_slugs = [slug.strip() for slug in slugs_raw.split(",") if slug.strip()]
        if not requested_slugs:
            return jsonify({"names": {}})

        rows = schemes_data[schemes_data["slug"].isin(requested_slugs)][["slug", "scheme_name"]]
        names = {}
        for _, row in rows.iterrows():
            slug = str(row["slug"])
            scheme_name = str(row["scheme_name"])
            names[slug] = translate_scheme_name(scheme_name, lang)

        return jsonify({"names": names})
    except Exception:
        return jsonify({"names": {}})


if __name__ == "__main__":
    ensure_signup_store()
    ensure_user_store()
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
