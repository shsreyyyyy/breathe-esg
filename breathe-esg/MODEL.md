# MODEL.md — Breathe ESG Data Model

## Overview

The data model is built around four core tables: `Tenant`, `DataSource`, `EmissionRecord`, and `AuditLog`. The design priorities are multi-tenancy, source-of-truth traceability, scope classification, unit normalization, and immutable audit trail.

---

## Tables

### 1. Tenant
Represents a client company. Every record is scoped to a tenant. This enables strict data isolation — an analyst logged in for Client A cannot see Client B's data.

```
Tenant
  id          PK
  name        Company name (e.g. "Acme Corp")
  slug        URL-safe unique identifier
  created_at  Timestamp
```

**Multi-tenancy approach:** Every `DataSource` and `EmissionRecord` has a FK to `Tenant`. All queries in the API filter by `tenant_id`. In production this would be enforced at the ORM level via a custom manager.

---

### 2. DataSource
Every file upload or ingestion batch creates one `DataSource` record. This is the source-of-truth tracker — it tells you exactly which file produced which rows, when, and whether it succeeded.

```
DataSource
  id            PK
  tenant        FK → Tenant
  source_type   SAP | UTILITY | TRAVEL
  file_name     Original file name
  uploaded_by   Username (string for now; FK to User in production)
  uploaded_at   Timestamp
  status        PENDING | PROCESSING | DONE | FAILED
  row_count     How many rows were successfully parsed
  error_count   How many rows failed to parse
  notes         Error messages from failed rows
```

**Why this exists:** Without `DataSource`, you cannot answer "which upload created this row?" or "were there parse errors in the February utility upload?" This is critical for audit readiness.

---

### 3. EmissionRecord
The central table. One row = one activity that produces emissions. Normalized from any of the three source types.

```
EmissionRecord
  id                    PK
  tenant                FK → Tenant
  source                FK → DataSource (source-of-truth link)

  -- Emission classification
  scope                 1 | 2 | 3  (GHG Protocol)
  category              FUEL_COMBUSTION | PURCHASED_GOODS | ELECTRICITY |
                        BUSINESS_TRAVEL | HOTEL_STAY | GROUND_TRANSPORT

  -- Activity data (raw, as received)
  activity_date         Date of the activity
  activity_description  Human-readable description
  quantity_raw          Original quantity from source
  unit_raw              Original unit from source (e.g. "GAL", "MWh", "miles")

  -- Normalized (for computation)
  quantity_normalized   Converted to SI unit
  unit_normalized       L (volume) | kWh (energy) | km (distance) | night

  -- Computed emissions
  emission_factor       kg CO2e per normalized unit
  emission_factor_source  e.g. "DEFRA 2023 - Diesel combustion"
  co2e_kg               Final computed kg CO2e

  -- Original row preserved
  raw_data              JSON — the exact row from the source file

  -- Analyst review
  status                PENDING | APPROVED | REJECTED | FLAGGED
  reviewed_by           Analyst identifier
  reviewed_at           Timestamp
  analyst_note          Free text
  is_flagged            Boolean
  flag_reason           Why it was flagged

  -- Audit
  created_at            When the record was created
  updated_at            Last update timestamp
  is_locked             True after audit sign-off; prevents edits
```

**Scope assignment logic:**
- Scope 1: Direct fuel combustion (diesel, petrol)
- Scope 2: Purchased electricity
- Scope 3: Business travel, hotel stays, ground transport, purchased goods

**Unit normalization:**
- All volumes → Liters
- All energy → kWh
- All distances → km

This means emission factors can be applied consistently regardless of what unit the source file used.

**Why store both raw and normalized?**
The raw values preserve the original source for audit purposes. The normalized values enable computation. If an emission factor is updated, you can recompute `co2e_kg` from `quantity_normalized` without re-parsing the original file.

---

### 4. AuditLog
Every analyst action (approve, reject, flag, lock) creates an immutable log entry. The `before_state` and `after_state` JSON fields capture exactly what changed.

```
AuditLog
  id              PK
  record          FK → EmissionRecord
  action          APPROVED | REJECTED | FLAG | LOCK | EDITED
  performed_by    Analyst identifier
  performed_at    Timestamp
  before_state    JSON snapshot before action
  after_state     JSON snapshot after action
  note            Optional analyst comment
```

**Why immutable?** Once written, audit log entries are never updated or deleted. In production this would be enforced by removing delete permissions from the audit log table entirely.

---

## Scope Classification (GHG Protocol)

| Scope | Category | Source |
|-------|----------|--------|
| 1 | FUEL_COMBUSTION | SAP |
| 2 | ELECTRICITY | Utility |
| 3 | PURCHASED_GOODS | SAP |
| 3 | BUSINESS_TRAVEL | Travel |
| 3 | HOTEL_STAY | Travel |
| 3 | GROUND_TRANSPORT | Travel |

---

## Emission Factors Used

| Category | Factor | Unit | Source |
|----------|--------|------|--------|
| Fuel Combustion (diesel) | 2.31 kg CO2e | per Liter | DEFRA 2023 |
| Purchased Goods | 0.50 kg CO2e | per kg | DEFRA 2023 |
| Electricity (India) | 0.233 kg CO2e | per kWh | CEA India 2023 |
| Business Travel (economy) | 0.255 kg CO2e | per km | DEFRA 2023 |
| Hotel Stay | 31.0 kg CO2e | per night | Cornell HSBI 2022 |
| Ground Transport | 0.21 kg CO2e | per km | DEFRA 2023 |

---

## What this model does NOT handle (intentional tradeoffs)

1. **User authentication** — `reviewed_by` is a plain string. Production would FK to a User table with roles (analyst, auditor, admin).
2. **Versioned emission factors** — factors are hardcoded. A `EmissionFactorVersion` table would allow historical recomputation.
3. **Currency normalization** — amount fields (e.g. `amount_usd` in travel) are stored in raw_data only, not normalized. Not needed for CO2e computation.
