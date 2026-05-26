# Breathe ESG — Emissions Data Ingestion Platform

A Django REST + React prototype for ingesting, normalizing, and reviewing ESG emissions data from three source types: SAP (fuel & procurement), utility portals (electricity), and corporate travel platforms (Concur).

## Live App
- **Frontend:** [deployed URL]
- **Backend API:** [deployed URL]/api/

## Quick Start (Local)

### Backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

### Frontend
```bash
cd frontend
npm install
REACT_APP_API_URL=http://localhost:8000/api npm start
```

## How to Test

1. Open the app → create a new client tenant
2. Go to **Upload** → select source type → upload a sample CSV from `/backend/sample_data/`
3. Go to **Records** → review rows, approve/reject/flag
4. Go to **Dashboard** → see CO₂e breakdown by scope

## Sample Data Files
- `backend/sample_data/sap_sample.csv` — 16 SAP fuel & procurement rows
- `backend/sample_data/utility_sample.csv` — 14 utility electricity billing rows
- `backend/sample_data/travel_sample.csv` — 20 corporate travel rows

## Architecture

```
breathe-esg/
├── backend/              Django REST API
│   ├── backend/          Project settings, URLs
│   ├── ingestion/        Models, views, parsers, serializers
│   └── sample_data/      Realistic sample CSVs
├── frontend/             React dashboard
├── MODEL.md              Data model documentation
├── DECISIONS.md          Design decisions and tradeoffs
├── TRADEOFFS.md          What was not built and why
└── SOURCES.md            Real-world source research
```

## Key Design Decisions

- **SAP:** SE16 flat file (semicolon CSV) — chosen over IDoc/OData for analyst accessibility
- **Utility:** Portal CSV export — chosen over PDF (brittle) and API (unavailable for most Indian utilities)
- **Travel:** Concur CSV — handles flights (with airport code distance lookup), hotels (per-night factor), and ground transport
- **Normalization:** All volumes → L, energy → kWh, distance → km before applying emission factors
- **Emission factors:** DEFRA 2023 + CEA India 2023 grid factor (0.233 kg CO₂e/kWh)
