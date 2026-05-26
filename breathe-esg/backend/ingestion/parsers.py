"""
Parsers for each data source type.
Each parser takes a file object and returns a list of normalized dicts
ready to be saved as EmissionRecord instances.
"""
import csv
import io
import decimal
from datetime import datetime, date


# ------------------------------------------------------------------
# Unit conversion helpers
# ------------------------------------------------------------------
UNIT_CONVERSIONS = {
    # Volume to Liters
    'L': 1,
    'LITERS': 1,
    'LITRE': 1,
    'LITRES': 1,
    'GAL': 3.78541,
    'GALLON': 3.78541,
    'GALLONS': 3.78541,
    'M3': 1000,
    'CBM': 1000,

    # Energy to kWh
    'KWH': 1,
    'MWH': 1000,
    'GWH': 1000000,
    'GJ': 277.778,
    'MJ': 0.277778,
    'BTU': 0.000293071,
    'MMBTU': 293.071,

    # Distance to km
    'KM': 1,
    'MI': 1.60934,
    'MILE': 1.60934,
    'MILES': 1.60934,
    'NM': 1.852,  # nautical miles for flights
}

# Emission factors (kg CO2e per normalized unit)
# Source: DEFRA 2023 / IPCC AR6
EMISSION_FACTORS = {
    'FUEL_COMBUSTION': {
        'factor': 2.31,  # kg CO2e per Liter of diesel
        'unit': 'L',
        'source': 'DEFRA 2023 - Diesel combustion'
    },
    'PURCHASED_GOODS': {
        'factor': 0.5,  # kg CO2e per kg of goods (simplified)
        'unit': 'kg',
        'source': 'DEFRA 2023 - Purchased goods average'
    },
    'ELECTRICITY': {
        'factor': 0.233,  # kg CO2e per kWh (India grid average 2023)
        'unit': 'kWh',
        'source': 'CEA India 2023 Grid Emission Factor'
    },
    'BUSINESS_TRAVEL': {
        'factor': 0.255,  # kg CO2e per km (economy class flight)
        'unit': 'km',
        'source': 'DEFRA 2023 - Economy class flight'
    },
    'HOTEL_STAY': {
        'factor': 31.0,  # kg CO2e per night
        'unit': 'night',
        'source': 'Cornell Hotel Sustainability Benchmarking 2022'
    },
    'GROUND_TRANSPORT': {
        'factor': 0.21,  # kg CO2e per km (average car)
        'unit': 'km',
        'source': 'DEFRA 2023 - Average car'
    },
}


def normalize_unit(quantity, unit):
    """Convert quantity to normalized unit. Returns (normalized_qty, normalized_unit)."""
    unit_upper = unit.upper().strip()
    factor = UNIT_CONVERSIONS.get(unit_upper, 1)
    normalized = float(quantity) * factor
    # Determine normalized unit based on input
    energy_units = {'KWH', 'MWH', 'GWH', 'GJ', 'MJ', 'BTU', 'MMBTU'}
    distance_units = {'KM', 'MI', 'MILE', 'MILES', 'NM'}
    volume_units = {'L', 'LITERS', 'LITRE', 'LITRES', 'GAL', 'GALLON', 'GALLONS', 'M3', 'CBM'}

    if unit_upper in energy_units:
        return normalized, 'kWh'
    elif unit_upper in distance_units:
        return normalized, 'km'
    elif unit_upper in volume_units:
        return normalized, 'L'
    else:
        return normalized, unit


def compute_co2e(category, quantity_normalized):
    """Compute kg CO2e from normalized quantity and emission factor."""
    ef = EMISSION_FACTORS.get(category)
    if not ef:
        return None, None, None
    co2e = float(quantity_normalized) * ef['factor']
    return co2e, ef['factor'], ef['source']


def parse_date(date_str):
    """Try multiple date formats common in SAP and utility exports."""
    formats = [
        '%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y',
        '%d-%m-%Y', '%Y%m%d', '%d.%m.%Y',
        '%B %d, %Y', '%b %d, %Y',
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt).date()
        except (ValueError, AttributeError):
            continue
    return date.today()  # fallback


def flag_suspicious(quantity_normalized, category, records_so_far):
    """Basic anomaly detection — flag if value is 3x the average of same category."""
    same_cat = [r['quantity_normalized'] for r in records_so_far if r.get('category') == category]
    if len(same_cat) < 3:
        return False, ''
    avg = sum(same_cat) / len(same_cat)
    if avg > 0 and float(quantity_normalized) > avg * 3:
        return True, f'Value {quantity_normalized:.2f} is >3x category average ({avg:.2f})'
    return False, ''


# ------------------------------------------------------------------
# SAP Parser — flat file CSV export (BAPI/SE16 style)
# Columns: BUDAT (date), MATNR (material), WERKS (plant),
#          MENGE (quantity), MEINS (unit), BKTXT (description)
# ------------------------------------------------------------------
def parse_sap(file_content):
    """
    Parse SAP flat file export.
    SAP SE16/BAPI CSV exports typically use semicolon delimiters,
    have German column headers in some configs, and inconsistent date formats.
    We handle both comma and semicolon delimiters.
    """
    records = []
    errors = []
    content = file_content.decode('utf-8-sig')  # handle BOM from SAP exports
    
    # Detect delimiter
    delimiter = ';' if content.count(';') > content.count(',') else ','
    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)

    # Column name mapping (German SAP headers → English)
    COL_MAP = {
        'BUDAT': 'date', 'Buchungsdatum': 'date', 'Posting Date': 'date',
        'MATNR': 'material', 'Material': 'material', 'Material Number': 'material',
        'WERKS': 'plant', 'Werk': 'plant', 'Plant': 'plant',
        'MENGE': 'quantity', 'Menge': 'quantity', 'Quantity': 'quantity',
        'MEINS': 'unit', 'Mengeneinheit': 'unit', 'Unit': 'unit',
        'BKTXT': 'description', 'Text': 'description', 'Description': 'description',
        'CATEGORY': 'category', 'Kategorie': 'category',
    }

    for i, row in enumerate(reader):
        try:
            # Normalize column names
            normalized_row = {}
            for k, v in row.items():
                mapped = COL_MAP.get(k.strip(), k.strip().lower())
                normalized_row[mapped] = v.strip() if v else ''

            date_val = parse_date(normalized_row.get('date', ''))
            quantity = float(normalized_row.get('quantity', '0').replace(',', '.'))
            unit = normalized_row.get('unit', 'L')
            description = normalized_row.get('description', '')
            plant = normalized_row.get('plant', 'UNKNOWN')

            # Determine category from material/description
            desc_lower = description.lower()
            if any(w in desc_lower for w in ['diesel', 'petrol', 'fuel', 'gas', 'benzin']):
                category = 'FUEL_COMBUSTION'
                scope = 1
            else:
                category = 'PURCHASED_GOODS'
                scope = 3

            qty_norm, unit_norm = normalize_unit(quantity, unit)
            co2e, ef, ef_source = compute_co2e(category, qty_norm)
            is_flagged, flag_reason = flag_suspicious(qty_norm, category, records)

            records.append({
                'scope': scope,
                'category': category,
                'activity_date': date_val,
                'activity_description': f"{description} | Plant: {plant}",
                'quantity_raw': quantity,
                'unit_raw': unit,
                'quantity_normalized': qty_norm,
                'unit_normalized': unit_norm,
                'emission_factor': ef,
                'emission_factor_source': ef_source or '',
                'co2e_kg': co2e,
                'raw_data': dict(row),
                'is_flagged': is_flagged,
                'flag_reason': flag_reason,
            })
        except Exception as e:
            errors.append(f"Row {i+2}: {str(e)}")

    return records, errors


# ------------------------------------------------------------------
# Utility Parser — portal CSV export (electricity bills)
# Columns: billing_period_start, billing_period_end, meter_id,
#          consumption_kwh, tariff, site_name
# ------------------------------------------------------------------
def parse_utility(file_content):
    """
    Parse utility portal CSV export.
    Utility portals export billing-period data which doesn't align with
    calendar months. We use billing_period_start as activity_date.
    """
    records = []
    errors = []
    content = file_content.decode('utf-8-sig')
    reader = csv.DictReader(io.StringIO(content))

    for i, row in enumerate(reader):
        try:
            row = {k.strip(): v.strip() for k, v in row.items()}
            
            date_val = parse_date(row.get('billing_period_start') or row.get('date') or '')
            consumption = float(row.get('consumption_kwh') or row.get('consumption') or 0)
            unit = row.get('unit', 'kWh')
            meter_id = row.get('meter_id', 'UNKNOWN')
            site = row.get('site_name') or row.get('site') or 'Unknown Site'
            tariff = row.get('tariff', '')

            qty_norm, unit_norm = normalize_unit(consumption, unit)
            co2e, ef, ef_source = compute_co2e('ELECTRICITY', qty_norm)
            is_flagged, flag_reason = flag_suspicious(qty_norm, 'ELECTRICITY', records)

            records.append({
                'scope': 2,
                'category': 'ELECTRICITY',
                'activity_date': date_val,
                'activity_description': f"Electricity — {site} | Meter: {meter_id} | Tariff: {tariff}",
                'quantity_raw': consumption,
                'unit_raw': unit,
                'quantity_normalized': qty_norm,
                'unit_normalized': unit_norm,
                'emission_factor': ef,
                'emission_factor_source': ef_source or '',
                'co2e_kg': co2e,
                'raw_data': dict(row),
                'is_flagged': is_flagged,
                'flag_reason': flag_reason,
            })
        except Exception as e:
            errors.append(f"Row {i+2}: {str(e)}")

    return records, errors


# ------------------------------------------------------------------
# Travel Parser — Concur/Navan style CSV export
# Columns: travel_date, employee_id, trip_type (FLIGHT/HOTEL/CAR),
#          origin, destination, distance_km, nights, amount_usd
# ------------------------------------------------------------------

# Airport distance lookup (sample — real impl would use an API or full DB)
AIRPORT_DISTANCES = {
    ('BOM', 'DEL'): 1148,
    ('DEL', 'BOM'): 1148,
    ('BOM', 'BLR'): 845,
    ('BLR', 'BOM'): 845,
    ('DEL', 'BLR'): 1740,
    ('BLR', 'DEL'): 1740,
    ('BOM', 'HYD'): 620,
    ('HYD', 'BOM'): 620,
    ('DEL', 'CCU'): 1305,
    ('CCU', 'DEL'): 1305,
    ('BOM', 'LHR'): 7194,
    ('LHR', 'BOM'): 7194,
    ('DEL', 'JFK'): 11761,
    ('JFK', 'DEL'): 11761,
}


def get_flight_distance(origin, destination):
    """Look up great-circle distance between airports. Returns km."""
    key = (origin.upper().strip(), destination.upper().strip())
    return AIRPORT_DISTANCES.get(key, 1000)  # default 1000km if unknown


def parse_travel(file_content):
    """
    Parse corporate travel platform CSV export (Concur/Navan style).
    Handles flights, hotels, and ground transport separately.
    Flights: compute distance from airport codes if not provided.
    Hotels: use nights as quantity.
    Ground: use distance_km.
    """
    records = []
    errors = []
    content = file_content.decode('utf-8-sig')
    reader = csv.DictReader(io.StringIO(content))

    for i, row in enumerate(reader):
        try:
            row = {k.strip(): v.strip() for k, v in row.items()}

            date_val = parse_date(row.get('travel_date') or row.get('date') or '')
            trip_type = (row.get('trip_type') or row.get('type') or 'FLIGHT').upper()
            origin = row.get('origin', '')
            destination = row.get('destination', '')
            employee = row.get('employee_id') or row.get('employee') or 'Unknown'

            if trip_type == 'FLIGHT':
                distance_str = row.get('distance_km') or row.get('distance') or '0'
                distance = float(distance_str) if distance_str else 0
                if distance == 0 and origin and destination:
                    distance = get_flight_distance(origin, destination)
                qty_norm, unit_norm = normalize_unit(distance, 'km')
                co2e, ef, ef_source = compute_co2e('BUSINESS_TRAVEL', qty_norm)
                category = 'BUSINESS_TRAVEL'
                scope = 3
                description = f"Flight: {origin} → {destination} | Employee: {employee}"

            elif trip_type == 'HOTEL':
                nights = float(row.get('nights') or row.get('quantity') or 1)
                qty_norm = nights
                unit_norm = 'night'
                co2e, ef, ef_source = compute_co2e('HOTEL_STAY', nights)
                category = 'HOTEL_STAY'
                scope = 3
                description = f"Hotel: {destination} | {nights} night(s) | Employee: {employee}"

            else:  # CAR / GROUND
                distance_str = row.get('distance_km') or row.get('distance') or '50'
                distance = float(distance_str) if distance_str else 50
                qty_norm, unit_norm = normalize_unit(distance, 'km')
                co2e, ef, ef_source = compute_co2e('GROUND_TRANSPORT', qty_norm)
                category = 'GROUND_TRANSPORT'
                scope = 3
                description = f"Ground transport: {origin} → {destination} | Employee: {employee}"

            is_flagged, flag_reason = flag_suspicious(qty_norm, category, records)

            records.append({
                'scope': scope,
                'category': category,
                'activity_date': date_val,
                'activity_description': description,
                'quantity_raw': qty_norm,
                'unit_raw': unit_norm,
                'quantity_normalized': qty_norm,
                'unit_normalized': unit_norm,
                'emission_factor': ef,
                'emission_factor_source': ef_source or '',
                'co2e_kg': co2e,
                'raw_data': dict(row),
                'is_flagged': is_flagged,
                'flag_reason': flag_reason,
            })
        except Exception as e:
            errors.append(f"Row {i+2}: {str(e)}")

    return records, errors
