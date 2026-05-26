from django.db import models
from django.contrib.auth.models import User


# ------------------------------------------------------------------
# Tenant (Client Company)
# ------------------------------------------------------------------
class Tenant(models.Model):
    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ------------------------------------------------------------------
# Data Source Upload — tracks every file/batch ingested
# ------------------------------------------------------------------
class DataSource(models.Model):
    SOURCE_TYPES = [
        ('SAP', 'SAP Fuel & Procurement'),
        ('UTILITY', 'Utility / Electricity'),
        ('TRAVEL', 'Corporate Travel'),
    ]
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('DONE', 'Done'),
        ('FAILED', 'Failed'),
    ]

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='sources')
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES)
    file_name = models.CharField(max_length=255)
    uploaded_by = models.CharField(max_length=255, default='analyst')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    row_count = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.source_type} — {self.file_name} ({self.uploaded_at.date()})"


# ------------------------------------------------------------------
# Emission Record — one normalized row from any source
# ------------------------------------------------------------------
class EmissionRecord(models.Model):
    SCOPE_CHOICES = [
        (1, 'Scope 1 — Direct'),
        (2, 'Scope 2 — Indirect Electricity'),
        (3, 'Scope 3 — Value Chain'),
    ]
    CATEGORY_CHOICES = [
        ('FUEL_COMBUSTION', 'Fuel Combustion'),
        ('PURCHASED_GOODS', 'Purchased Goods & Services'),
        ('ELECTRICITY', 'Electricity Consumption'),
        ('BUSINESS_TRAVEL', 'Business Travel'),
        ('HOTEL_STAY', 'Hotel Stay'),
        ('GROUND_TRANSPORT', 'Ground Transport'),
    ]
    STATUS_CHOICES = [
        ('PENDING', 'Pending Review'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('FLAGGED', 'Flagged / Suspicious'),
    ]

    # Tenant + source tracking
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='records')
    source = models.ForeignKey(DataSource, on_delete=models.CASCADE, related_name='records')

    # Emission classification
    scope = models.IntegerField(choices=SCOPE_CHOICES)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)

    # Activity data (raw, as received from source)
    activity_date = models.DateField()
    activity_description = models.CharField(max_length=500)
    quantity_raw = models.DecimalField(max_digits=18, decimal_places=4)
    unit_raw = models.CharField(max_length=50)  # e.g. "L", "kWh", "km", "miles"

    # Normalized quantity (always in SI: kWh for energy, km for distance, L for volume)
    quantity_normalized = models.DecimalField(max_digits=18, decimal_places=4)
    unit_normalized = models.CharField(max_length=50)

    # Computed emissions
    emission_factor = models.DecimalField(max_digits=12, decimal_places=6, null=True)
    emission_factor_source = models.CharField(max_length=255, blank=True)  # e.g. "DEFRA 2023"
    co2e_kg = models.DecimalField(max_digits=18, decimal_places=4, null=True)  # kg CO2e

    # Source-specific metadata (stored as raw JSON-like text)
    raw_data = models.JSONField(default=dict)  # original row from source

    # Analyst review
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    reviewed_by = models.CharField(max_length=255, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    analyst_note = models.TextField(blank=True)
    is_flagged = models.BooleanField(default=False)
    flag_reason = models.CharField(max_length=500, blank=True)

    # Audit trail
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_locked = models.BooleanField(default=False)  # locked after audit sign-off

    class Meta:
        ordering = ['-activity_date']

    def __str__(self):
        return f"{self.tenant} | {self.category} | {self.activity_date} | {self.co2e_kg} kg CO2e"


# ------------------------------------------------------------------
# Audit Log — every change to a record is tracked
# ------------------------------------------------------------------
class AuditLog(models.Model):
    record = models.ForeignKey(EmissionRecord, on_delete=models.CASCADE, related_name='audit_logs')
    action = models.CharField(max_length=100)  # e.g. "APPROVED", "FLAG_RAISED", "EDITED"
    performed_by = models.CharField(max_length=255)
    performed_at = models.DateTimeField(auto_now_add=True)
    before_state = models.JSONField(default=dict)
    after_state = models.JSONField(default=dict)
    note = models.TextField(blank=True)

    def __str__(self):
        return f"{self.action} on Record#{self.record_id} by {self.performed_by}"
