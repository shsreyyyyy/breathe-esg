from django.urls import path
from . import views

urlpatterns = [
    path('tenants/', views.tenant_list),
    path('upload/', views.upload_file),
    path('records/', views.record_list),
    path('records/<int:pk>/', views.record_detail),
    path('records/<int:pk>/audit/', views.audit_log),
    path('sources/', views.source_list),
    path('dashboard/', views.dashboard_stats),
]
