# [Day 4] Streamlit Dashboard App — Workora Data Science (Task 2)

This repository completes **Day 4 · Task 2: Streamlit Dashboard App** for the Data Science track. It deploys an interactive **Streamlit** historical sales analysis dashboard featuring KPI cards, interactive Altair time-series and category-by-region charts, dynamic sidebar filtering, optional CSV upload with strict schema/filter validation, and automated tests including `streamlit.testing.v1.AppTest`.

## Design Choices
1. **Separation of Analytics & UI (`src/sales_analytics.py` vs. `app.py`):** Isolating CSV validation, date/category filtering, KPI math, and aggregations into pure Python functions allows fast unit testing without UI coupling while keeping `app.py` focused on layout and interactive controls.
2. **Interactive Altair Charts Over Static Images:** Using Altair (`mark_line(point=True).interactive()` and stacked `mark_bar()`) gives users hover tooltips, pan/zoom exploration, and responsive sizing natively inside Streamlit without extra plotting-server overhead.
3. **Fail-Safe Input Validation (`InputValidationError` -> `st.error`):** Both uploaded CSVs (required columns, valid dates, non-negative units/revenue) and sidebar filter combinations (inverted date ranges, empty region/category selections, zero matching rows) are validated up front and displayed via `st.error(...)` with `st.stop()` rather than crashing with tracebacks.
4. **Cached Default Loading (`@st.cache_data`) & `AppTest` Coverage:** Caching `data/historical_sales.csv` keeps interactive filter updates instantaneous, and `streamlit.testing.v1.AppTest` verifies the live Streamlit widget tree and error states automatically.

## Project Structure
- `app.py` — Streamlit web application rendering KPIs, interactive Altair charts, sidebar filters, CSV upload, and regional/category breakdown table.
- `src/sales_analytics.py` — Schema/filter validation (`InputValidationError`), sample sales generator, KPI calculation, and time-series/category aggregations.
- `data/historical_sales.csv` — 36-month historical sales dataset (`576` records across 4 regions and 4 categories, 2024–2026).
- `tests/test_sales_dashboard.py` — Automated `unittest` + Streamlit `AppTest` suite verifying aggregations, validation errors, widget rendering, and error banners.
- `requirements.txt` & `environment.yml` — Dependencies (`streamlit`, `altair`, `pandas`, `numpy`).

---

## How to Run It

### 1. Clone the Repository
```bash
git clone https://github.com/akshay0779/workora-streamlit-sales-dashboard.git
cd workora-streamlit-sales-dashboard
```

### 2. Set Up the Environment
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Launch the Streamlit Dashboard
```bash
streamlit run app.py
```
Then open the local URL printed in the terminal (typically `http://localhost:8501`).

### 4. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```
