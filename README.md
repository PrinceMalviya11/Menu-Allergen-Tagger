# Menu Allergen Tagger

**Menu Allergen Tagger** is a local Django + SQLite web application and conservative AI classification system designed to tag restaurant menu dishes for **dietary category** (`veg`, `egg`, `non-veg`) and **major allergens** (`nuts`, `dairy`, `gluten`), while routing uncertain or conflicting items to a **human review workflow**.

---

## Objectives

- Process 300 menu dishes across 8 restaurants from `menu.csv` without modifying the original input dataset.
- Support short, incomplete, missing, English, Hindi (Devanagari), and Hinglish (mixed) descriptions.
- Prioritize food safety: never assume an unknown dish is vegetarian, never assume an unmentioned allergen is absent, and route uncertain dishes to human review.
- Keep original AI predictions (`DishPrediction`) separate from human-verified labels (`HumanReview`).
- Export a validated `tags.csv` with exact column order (`id,diet,nuts,dairy,gluten,needs_review`) preserving input dish IDs and row order.

---

## Technology Stack

- **Backend:** Python 3.11+, Django 5.2
- **Database:** SQLite (`db.sqlite3`) via Django ORM
- **Frontend:** HTML5, CSS3, Bootstrap 5, JavaScript
- **Charts:** Chart.js 4
- **Data Processing & AI:** Pandas, NumPy, Scikit-learn (`TfidfVectorizer` + cosine similarity auxiliary check), Python `re`, Unicode NFKC normalization, rule-based Hindi/English NLP

---

## Features

1. **Dashboard:** Live SQLite KPIs (12 metrics) and 4 interactive Chart.js visualizations (Diet distribution, Allergen distribution, Auto-tagging vs Human Review, and Restaurant-wise dish counts).
2. **Restaurant Management:** Full CRUD (add, edit, delete, view details, dish counts) for restaurants.
3. **Dish Management:** Search and multi-criteria filtering (by restaurant, diet, allergen, and review status), plus manual dish CRUD and inspection.
4. **CSV Dataset Upload & Validation:** UTF-8 check, standard CSV quoting, required column check, duplicate ID detection, price validation, empty description handling, benchmark count validation (300 dishes / 8 restaurants), and duplicate import protection.
5. **AI Diet Classification Engine:** Independent Hindi + English + Hinglish rule engine with negation handling (`eggless`, `no egg`), meat/fish precedence, and auxiliary Scikit-learn TF-IDF conflict detection.
6. **Allergen Detection Engine:** Independent detectors for `nuts`, `dairy`, and `gluten` with plant-milk (`coconut milk`) and gluten-free flour (`rice flour`) guards, plus ingredient evidence logging.
7. **Confidence & Review Logic:** Configurable thresholds in `config/settings.py` (`TAGGING_CONFIG`) that route any unknown, low-confidence, or conflicting prediction to human review.
8. **Human Review Panel:** Side-by-side inspection of AI predictions, heuristic confidence scores, matched evidence, and review reasons, with Approve, Reject, and Audit Notes actions.
9. **Final Report & `tags.csv` Export:** Validation checks (row count, unique IDs, row order, allowed labels, `needs_review` rules) and one-click `Download tags.csv`.

---

## Dataset Specification

### Input CSV Format (`dataset/menu.csv`)

UTF-8 encoded CSV with standard quoting and 5 required columns:

| Column | Description |
|---|---|
| `id` | Unique dish identifier (e.g., `D-001`) |
| `restaurant` | Restaurant name (8 expected) |
| `dish_name` | Menu dish name |
| `description` | Dish description (may be empty, English, Hindi, or mixed) |
| `price` | Price in INR |

### Output CSV Format (`output/tags.csv`)

UTF-8 encoded CSV containing exactly 6 columns in strict order:

`id,diet,nuts,dairy,gluten,needs_review`

- **Allowed `diet` values:** `veg`, `egg`, `non-veg` (empty when `needs_review=yes`)
- **Allowed allergen values (`nuts`, `dairy`, `gluten`):** `yes`, `no` (empty when `needs_review=yes`)
- **Allowed `needs_review` values:** `yes`, `no`
- Example unreviewed row: `D-002,,,,,yes`

---

## Project Structure

```text
Project/
├── manage.py
├── requirements.txt
├── README.md
├── db.sqlite3
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── restaurants/
├── dishes/
├── tagging/
│   ├── importer.py
│   ├── exporter.py
│   ├── models.py
│   ├── tests.py
│   └── services/
│       ├── normalizer.py
│       ├── diet_classifier.py
│       ├── allergen_detector.py
│       ├── confidence.py
│       └── pipeline.py
├── reviews/
├── reports/
├── templates/
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── media/
├── dataset/
│   └── menu.csv
└── output/
    └── tags.csv
```

---

## Installation & Setup (Windows PowerShell)

1. **Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Apply database migrations:**
   ```powershell
   python manage.py migrate
   ```

4. **Run the development server:**
   ```powershell
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser for direct dashboard access (no login required).

---

## Usage Workflow

1. **Upload Dataset:** Navigate to **4. Upload menu.csv**, choose `dataset/menu.csv`, click **Validate Only** or **Validate & Import to SQLite** to load all 300 dishes and 8 restaurants.
2. **Run AI Processing:** Click **Run AI Tagging** (or **5. AI Tagging -> Process All Dishes**) to evaluate diet, nuts, dairy, gluten, evidence, and confidence thresholds.
3. **Human Review:** Open **6. Human Review** to inspect flagged dishes, view matched evidence and review reasons, correct labels if needed, and click **Approve Labels** (or **Reject Prediction**). Approving automatically regenerates `output/tags.csv`.
4. **Final Results & Export:** Open **7. Final Results** to verify validation status and unresolved counts, then click **8. Download tags.csv** to download `tags.csv`.

---

## Running Tests

Run the full Django automated test suite:

```powershell
python manage.py test -v 2
```

The test suite verifies UTF-8 and Hindi text handling, empty descriptions, duplicate ID rejection, restaurant imports, diet/allergen classification, negation and false-positive guards, human review isolation, 300-row dataset processing, exact `tags.csv` column order, ID preservation, and output label validation.

---

## Scaling to 50,000 Dishes/Week & Establishing Trust (Design Note)

- **Batch CSV Ingestion & Validation (Implemented vs. Future):** *Implemented:* Row-wise streaming `csv.DictReader` validation checks UTF-8 encoding, schema headers, prices, and duplicate IDs in-memory and inserts records via `bulk_create` inside a single SQLite transaction. *Future improvement:* Split 50,000-row weekly uploads into chunked batches (e.g., 1,000 rows per transaction) with per-chunk error reports and idempotent upsert keys.
- **Background Processing & Asynchronous Workers (Future Improvement):** *Implemented:* Tagging runs synchronously inside the Django web request for 300 dishes. *Future improvement:* Offload batch ingestion and NLP tagging to asynchronous worker queues (such as Celery or Django-Q2 with retryable tasks and progress tracking) so large weekly imports never block HTTP requests.
- **Multilingual Dictionaries & Text Normalization (Implemented vs. Future):** *Implemented:* Unicode NFKC normalization, Devanagari script detection, Hinglish transliteration matching, negation masking (`eggless`, `dairy free`), and plant-milk/non-wheat flour guards. *Future improvement:* Expand versioned regional Indian culinary dictionaries (Marathi, Tamil, Bengali, Gujarati transliterations) and synonym tables maintained by culinary specialists.
- **Conservative Allergen Detection & Human Review (Implemented vs. Future):** *Implemented:* Any missing description, vague phrase, opaque gravy/compound term, conflict (`mayonnaise`), or unconfirmed allergen routes the dish to human review (`needs_review=yes`) instead of guessing `no`. *Future improvement:* Add confidence-ranked triage queues (prioritizing high-order-volume dishes and restaurant-level template inheritance) to keep weekly review load manageable.
- **Validation Against Labeled Ground Truth & Allergen Recall (Future Improvement):** *Implemented:* Heuristic rule thresholds and structural export validation ensure schema safety. *Future improvement:* Maintain a gold-standard human-labeled validation benchmark evaluated weekly on precision, F1, and especially **allergen recall** (minimizing false negatives where a true allergen is missed).
- **Monitoring Reviewer Corrections & Periodic Updates (Implemented vs. Future):** *Implemented:* `HumanReview` stores reviewer corrections and notes separately from immutable `DishPrediction` records for auditability. *Future improvement:* Aggregate disagreement rates between `DishPrediction` and `HumanReview` on dashboards to flag drifting restaurant terminology and trigger periodic rule dictionary and classifier updates.

---

## Known Limitations

- Rule-based keyword matching cannot detect unstated cross-contamination, frying oil sharing, or secret kitchen ingredients not written on the menu.
- Heuristic confidence scores (`0.0–0.96`) represent rule-evidence strength rather than statistically calibrated probabilities.
- SQLite is intended for single-node local execution; concurrent multi-reviewer production deployments at 50,000 dishes/week should migrate to a client-server database alongside async workers.
