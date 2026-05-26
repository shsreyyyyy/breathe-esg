from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Tenant, DataSource, EmissionRecord, AuditLog
from .serializers import (
    TenantSerializer, DataSourceSerializer,
    EmissionRecordSerializer, AuditLogSerializer
)
from .parsers import parse_sap, parse_utility, parse_travel


# ------------------------------------------------------------------
# Tenants
# ------------------------------------------------------------------
@api_view(['GET', 'POST'])
def tenant_list(request):
    if request.method == 'GET':
        tenants = Tenant.objects.all()
        return Response(TenantSerializer(tenants, many=True).data)
    serializer = TenantSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=400)


# ------------------------------------------------------------------
# Upload endpoint — handles all 3 source types
# ------------------------------------------------------------------
@api_view(['POST'])
def upload_file(request):
    """
    POST /api/upload/
    Form fields: source_type (SAP|UTILITY|TRAVEL), tenant_id, file
    """
    source_type = request.data.get('source_type', '').upper()
    tenant_id = request.data.get('tenant_id')
    uploaded_file = request.FILES.get('file')

    if not all([source_type, tenant_id, uploaded_file]):
        return Response({'error': 'source_type, tenant_id, and file are required'}, status=400)

    if source_type not in ['SAP', 'UTILITY', 'TRAVEL']:
        return Response({'error': 'source_type must be SAP, UTILITY, or TRAVEL'}, status=400)

    try:
        tenant = Tenant.objects.get(id=tenant_id)
    except Tenant.DoesNotExist:
        return Response({'error': 'Tenant not found'}, status=404)

    # Create DataSource record
    ds = DataSource.objects.create(
        tenant=tenant,
        source_type=source_type,
        file_name=uploaded_file.name,
        status='PROCESSING',
    )

    # Parse file
    file_content = uploaded_file.read()
    parsers = {'SAP': parse_sap, 'UTILITY': parse_utility, 'TRAVEL': parse_travel}
    
    try:
        records, errors = parsers[source_type](file_content)
    except Exception as e:
        ds.status = 'FAILED'
        ds.notes = str(e)
        ds.save()
        return Response({'error': f'Parse failed: {str(e)}'}, status=500)

    # Save records
    saved = 0
    for rec in records:
        EmissionRecord.objects.create(
            tenant=tenant,
            source=ds,
            **rec,
        )
        saved += 1

    ds.status = 'DONE'
    ds.row_count = saved
    ds.error_count = len(errors)
    ds.notes = '\n'.join(errors) if errors else ''
    ds.save()

    return Response({
        'source_id': ds.id,
        'rows_saved': saved,
        'errors': errors,
        'message': f'Successfully ingested {saved} records from {source_type} file.'
    }, status=201)


# ------------------------------------------------------------------
# Records — list with filters
# ------------------------------------------------------------------
@api_view(['GET'])
def record_list(request):
    """
    GET /api/records/?tenant_id=1&status=PENDING&source_type=SAP&scope=1
    """
    qs = EmissionRecord.objects.select_related('tenant', 'source').all()

    tenant_id = request.query_params.get('tenant_id')
    rec_status = request.query_params.get('status')
    source_type = request.query_params.get('source_type')
    scope = request.query_params.get('scope')
    flagged = request.query_params.get('flagged')

    if tenant_id:
        qs = qs.filter(tenant_id=tenant_id)
    if rec_status:
        qs = qs.filter(status=rec_status)
    if source_type:
        qs = qs.filter(source__source_type=source_type)
    if scope:
        qs = qs.filter(scope=scope)
    if flagged == 'true':
        qs = qs.filter(is_flagged=True)

    return Response(EmissionRecordSerializer(qs, many=True).data)


# ------------------------------------------------------------------
# Record detail + approve/reject/flag actions
# ------------------------------------------------------------------
@api_view(['GET', 'PATCH'])
def record_detail(request, pk):
    try:
        record = EmissionRecord.objects.get(pk=pk)
    except EmissionRecord.DoesNotExist:
        return Response({'error': 'Not found'}, status=404)

    if request.method == 'GET':
        return Response(EmissionRecordSerializer(record).data)

    # PATCH — analyst actions
    if record.is_locked:
        return Response({'error': 'Record is locked for audit. Cannot modify.'}, status=403)

    before = {
        'status': record.status,
        'analyst_note': record.analyst_note,
        'is_flagged': record.is_flagged,
    }

    action = request.data.get('action', '').upper()
    note = request.data.get('note', '')

    if action == 'APPROVE':
        record.status = 'APPROVED'
    elif action == 'REJECT':
        record.status = 'REJECTED'
    elif action == 'FLAG':
        record.status = 'FLAGGED'
        record.is_flagged = True
        record.flag_reason = note
    elif action == 'LOCK':
        record.is_locked = True
    else:
        return Response({'error': 'action must be APPROVE, REJECT, FLAG, or LOCK'}, status=400)

    record.analyst_note = note
    record.reviewed_by = request.data.get('reviewed_by', 'analyst')
    record.reviewed_at = timezone.now()
    record.save()

    after = {
        'status': record.status,
        'analyst_note': record.analyst_note,
        'is_flagged': record.is_flagged,
    }

    AuditLog.objects.create(
        record=record,
        action=action,
        performed_by=record.reviewed_by,
        before_state=before,
        after_state=after,
        note=note,
    )

    return Response(EmissionRecordSerializer(record).data)


# ------------------------------------------------------------------
# Dashboard summary stats
# ------------------------------------------------------------------
@api_view(['GET'])
def dashboard_stats(request):
    """GET /api/dashboard/?tenant_id=1"""
    tenant_id = request.query_params.get('tenant_id')
    qs = EmissionRecord.objects.all()
    if tenant_id:
        qs = qs.filter(tenant_id=tenant_id)

    total_co2e = sum(float(r.co2e_kg or 0) for r in qs)
    
    scope_breakdown = {}
    for scope in [1, 2, 3]:
        scope_qs = qs.filter(scope=scope)
        scope_breakdown[f'scope_{scope}'] = {
            'count': scope_qs.count(),
            'co2e_kg': sum(float(r.co2e_kg or 0) for r in scope_qs),
        }

    return Response({
        'total_records': qs.count(),
        'total_co2e_kg': round(total_co2e, 2),
        'pending': qs.filter(status='PENDING').count(),
        'approved': qs.filter(status='APPROVED').count(),
        'rejected': qs.filter(status='REJECTED').count(),
        'flagged': qs.filter(is_flagged=True).count(),
        'scope_breakdown': scope_breakdown,
        'by_source': {
            'SAP': qs.filter(source__source_type='SAP').count(),
            'UTILITY': qs.filter(source__source_type='UTILITY').count(),
            'TRAVEL': qs.filter(source__source_type='TRAVEL').count(),
        }
    })


# ------------------------------------------------------------------
# Data sources list
# ------------------------------------------------------------------
@api_view(['GET'])
def source_list(request):
    tenant_id = request.query_params.get('tenant_id')
    qs = DataSource.objects.all()
    if tenant_id:
        qs = qs.filter(tenant_id=tenant_id)
    return Response(DataSourceSerializer(qs, many=True).data)


# ------------------------------------------------------------------
# Audit log for a record
# ------------------------------------------------------------------
@api_view(['GET'])
def audit_log(request, pk):
    logs = AuditLog.objects.filter(record_id=pk)
    return Response(AuditLogSerializer(logs, many=True).data)
