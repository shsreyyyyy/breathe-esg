# TRADEOFFS.md — Three Things I Deliberately Did Not Build

## 1. User Authentication and Role-Based Access Control

**What it would look like:** JWT-based auth with roles: Admin (create tenants, manage users), Analyst (review and approve records), Auditor (read-only, can lock records), Uploader (file ingestion only).

**Why I skipped it:** Auth is table stakes engineering but adds 4–6 hours of implementation time with zero differentiation. The assignment is evaluating data model quality and source handling, not my ability to implement Django REST Framework TokenAuthentication. The reviewed_by field stores a plain string as a placeholder — the FK relationship to a User model is the obvious next step.

**What breaks without it:** Anyone with the URL can access any tenant's data. Not acceptable for production. Acceptable for a 4-day prototype being reviewed by a technical team.

---

## 2. Versioned Emission Factors with Historical Recomputation

**What it would look like:** An `EmissionFactor` table with `(category, version, valid_from, valid_to, factor, source)`. When DEFRA releases updated 2024 factors, an analyst can apply them to all existing records and see how the numbers change. A `recompute` endpoint would recalculate `co2e_kg` for all records in a date range.

**Why I skipped it:** The hardcoded factors in `parsers.py` are correct for 2023-2024 data. Versioning adds a database migration, a new model, UI to manage factors, and recomputation logic — roughly a day of work. The current design stores `emission_factor` and `emission_factor_source` on each record, which means the factor used at ingestion time is preserved. Recomputation is possible but manual. This is the most painful production gap.

---

## 3. Automated Anomaly Detection Beyond Simple Threshold Flagging

**What it would look like:** Statistical outlier detection using z-scores or IQR across historical records for the same meter/plant/employee. Time-series analysis to flag a sudden 40% spike in electricity consumption at a site. Cross-source consistency checks (e.g. SAP shows 10,000L of diesel for Plant01 but travel data shows only 2 company vehicles assigned there).

**What I built instead:** A simple "flag if value is >3x the category average" rule applied during ingestion. This catches obvious outliers (the 25,000L diesel row in the SAP sample data will be flagged).

**Why I skipped the full version:** Meaningful anomaly detection requires historical data to establish baselines. With only one upload, there's no history. The detection logic needs at least 3 months of data to compute meaningful averages. Building the UI for configuring thresholds and the ML pipeline for time-series analysis would take longer than the entire rest of the project. The current implementation demonstrates the concept — the analyst still has the final say.
