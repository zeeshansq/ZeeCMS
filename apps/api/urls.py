from django.urls import path
from . import views

app_name = 'api'

urlpatterns = [
    path('health/', views.health, name='health'),
    path('departments/', views.department_list, name='department_list'),
    path('departments/<slug:dept_slug>/', views.department_detail, name='department_detail'),
    path('departments/<slug:dept_slug>/pages/', views.department_pages, name='department_pages'),
    path('departments/<slug:dept_slug>/news/', views.department_news, name='department_news'),
    path('departments/<slug:dept_slug>/files/', views.department_files, name='department_files'),
    path('departments/<slug:dept_slug>/files/upload/', views.department_file_upload, name='department_file_upload'),
    path('departments/<slug:dept_slug>/audit/', views.department_audit, name='department_audit'),
]
