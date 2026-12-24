from django.urls import path
from . import views

app_name = 'audit'

urlpatterns = [
    path('portal/org/audit/', views.org_audit_log, name='org_audit'),
    path('portal/<slug:dept_slug>/audit/', views.dept_audit_log, name='dept_audit'),
]
