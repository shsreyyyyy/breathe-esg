# DECISIONS.md — Ambiguities Resolved

## SAP: Which export format?

**Chose:** Flat file CSV (SE16/BAPI style), semicolon-delimited.

**Why not IDoc:** IDocs are XML-based EDI documents used for inter-system integration. They require an SAP middleware layer (ALE/EDI) to generate. A sustainability analyst exporting data for ESG reporting would use SE16 (table browser) or a custom BAPI extraction, which produces flat CSVs.

**Why not OData:** SAP OData services require S/4HANA and API credentials. Most enterprise clients on older SAP versions don't have this.

**What I handle:** Material movements from MSEG/EKBE tables. Specifically fuel consumption records (MENGE + MEINS = quantity + unit) with posting date (BUDAT), plant (WERKS), and text description (BKTXT).

**What I ignore:** Cost center allocations, G/L account codes, batch management, multi-currency amounts, and the full complexity of MM/FI integration. In a real deployment, we'd need a mapping table for WERKS (plant codes) → physical locations.

**German headers:** SAP exports in German locale have headers like "Buchungsdatum" instead of "Posting Date". I handle this with a column name mapping dictionary in the parser.

---

## Utility: Which mode?

**Chose:** Portal CSV export.

**Why not PDF bill:** PDF parsing is brittle. Every utility has a different bill layout. Tabula/pdfplumber can extract tables but break on layout changes. Not defensible for production.

**Why not API:** Very few Indian utilities offer machine-readable APIs. BESCOM, MSEDCL, TATA Power — none have public consumption APIs. The facilities team universally downloads CSVs from the portal.

**Billing period vs calendar month:** Utility bills cover billing cycles (e.g. Jan 15 – Feb 14) not calendar months. I use `billing_period_start` as the activity date and store both start and end in the description. Aligning to calendar months would require proration logic — noted as a known gap.

---

## Travel: Which platform and columns?

**Chose:** Concur CSV export format.

**Why Concur over Navan:** Concur has larger enterprise market share in India. Navan is growing but mostly US-focused. The CSV export structure is similar anyway.

**Flight distances:** Concur sometimes provides distance, sometimes only origin/destination airport codes. I built a small airport distance lookup table for common Indian routes + major international routes. For unknown pairs, I default to 1000km with a flag. Production would use the OpenFlights database or Great Circle Mapper API.

**Hotel emissions:** Concur provides hotel name and city, but not property-level energy data. I use a per-night average from Cornell Hotel Sustainability Benchmarking Index (31 kg CO2e/night). Production would use HCMI property-level data if available.

**Category detection:** Trip type (FLIGHT/HOTEL/CAR) is a column in the CSV. If missing, I default to FLIGHT. Production would need more robust classification.

---

## What I would ask the PM

1. "Are client SAP systems on-premise or S/4HANA Cloud? This determines if OData is viable."
2. "Do utility meters have AMI (smart meters)? If yes, hourly data is available via API."
3. "Should hotel emissions use location-adjusted factors (e.g. India vs UK)?"
4. "How many tenants are expected? This affects whether SQLite is acceptable for the prototype."
5. "Is Scope 3 Category 1 (Purchased Goods) in scope? The SAP data is ambiguous between fuel and goods procurement."
