# SOURCES.md — Real-World Source Research

## 1. SAP — Fuel & Procurement Data

**Format researched:** SAP SE16 flat file export (table browser) and BAPI_GOODSMVT_GETDETAIL output.

**What I learned:**
SAP stores material movements in table MSEG (document segment: material) linked to MKPF (document header). A sustainability team extracting fuel consumption would query MSEG filtered by movement type 201 (goods issue to cost center) or 261 (goods issue to production order), joining to MARA for material descriptions.

Exports from SE16 use semicolons as delimiters in European system configurations (German locale is common since SAP is a German company). Column headers can be the technical field name (BUDAT, MATNR, MENGE, MEINS) or the short description depending on the export settings. Date format is typically YYYYMMDD in raw exports.

Plant codes (WERKS) are meaningless without a plant master lookup — PLANT01 could be anything. Units (MEINS) use SAP internal codes: "L" for liters, "ST" for pieces, "KG" for kilograms, "GAL" for gallons.

**Sample data design:**
I created 16 rows covering Jan–Apr 2024 with a mix of diesel fuel (FUEL_COMBUSTION → Scope 1) and goods procurement (PURCHASED_GOODS → Scope 3) across three plants. One row (25,000L diesel for PLANT03 in March) is intentionally anomalous to trigger the flagging logic.

German column headers (BUDAT, MATNR, WERKS, MENGE, MEINS, BKTXT) are used to match realistic SAP exports.

**What would break in production:**
- Plants need a master data lookup table (WERKS → location name, country, timezone)
- Material numbers (MATNR) need a classification to determine if they're fuel vs. goods
- Currency fields are ignored (DMBTR = local currency amount) — relevant for Scope 3 spend-based calculations
- Multiple currencies across plants would require FX normalization
- SAP sometimes exports numbers with European formatting (1.000,50 instead of 1000.50)

---

## 2. Utility — Electricity Data

**Format researched:** Portal CSV export from Indian utility portals (BESCOM, MSEDCL, TATA Power portal) and GreenButton XML standard.

**What I learned:**
Indian utility portals (BESCOM for Bangalore, MSEDCL for Maharashtra) provide bill download in PDF and sometimes CSV. The CSV export typically includes: account number, meter ID, billing period start/end, meter reading (units consumed in kWh), tariff category, and amount billed.

Key complexity: billing periods don't align with calendar months. A bill might cover Dec 18 – Jan 19. For monthly reporting, this requires either: (a) using billing_period_start as the activity month, or (b) prorating consumption across calendar months. We chose (a) for simplicity.

Indian utilities use kWh as the standard unit. Some industrial consumers have demand charges (kVA) in addition to consumption (kWh) — we only handle consumption.

Tariff categories matter: HT (High Tension) industrial tariffs have different rates and sometimes renewable energy components. We store the tariff but don't use it for emission factor adjustment (could use location-adjusted grid factors in production).

**Sample data design:**
4 meters (BLR-001, BLR-002, MUM-001, DEL-001) across 3 cities, Jan–Apr 2024. The Delhi meter (DEL-001) is only present from March — simulating a new facility coming online. One row has a trailing space in the amount field (intentional messiness to test the parser's strip() calls).

**What would break in production:**
- PDF bills from some utilities require OCR
- Meters with AMI (smart meters) can provide 15-minute interval data — our model stores one row per billing period, not interval data
- Some sites have multiple meters (sub-meters for HVAC, lighting, production) that need to be aggregated
- Market-based Scope 2 accounting (using renewable energy certificates) requires tariff data we don't parse
- The India grid emission factor (0.233 kg CO2e/kWh) is a national average; state-level factors vary significantly

---

## 3. Corporate Travel — Concur/Navan

**Format researched:** Concur Expense Export (CSV), Concur Travel Itinerary Report, and Navan API documentation.

**What I learned:**
Concur's standard export includes: transaction date, employee ID, expense type, merchant, amount, currency, city, and for travel bookings: origin, destination, class of service, ticket number. Concur does not always provide distance — it provides origin and destination airport codes (IATA 3-letter codes).

Navan's API (v1) exposes trips as JSON with segments: flight segments include IATA origin/destination and sometimes carbon_kg computed by Navan's own model. Hotel segments include property name, check-in/out dates, city. Ground transport includes vendor (Uber/Lyft), distance sometimes.

Class of service matters significantly for emission factors:
- Economy: 0.255 kg CO2e/km
- Business: 0.429 kg CO2e/km  
- First: 0.597 kg CO2e/km

We default to economy for all flights since class data isn't always in the export.

**Sample data design:**
20 trips across Jan–Apr 2024, covering all three categories (FLIGHT, HOTEL, CAR). Mix of domestic Indian routes (BOM-DEL, BLR-BOM etc.) and two international trips (BOM-LHR, DEL-JFK) to test the airport distance lookup. Airport codes that don't exist in the lookup table default to 1000km with a flag.

Employee IDs are anonymized (EMP001–EMP007). Trip purposes are included as they'd appear in Concur's "Business Purpose" field.

**What would break in production:**
- Airport distance table covers ~12 routes; production needs the full OpenFlights database (~3,000 airports, 50,000+ routes)
- Class of service is not captured — significant underestimation for frequent business class flyers
- Hotel property-level emission factors (HCMI data) would replace the Cornell per-night average
- Ground transport category needs to distinguish taxi vs. rideshare vs. rental car vs. rail (different emission factors)
- Multi-leg flights (BOM → DXB → LHR) appear as separate segments in Concur but should be summed as one trip
