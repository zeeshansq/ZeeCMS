from django.urls import path
from . import views

app_name = 'filestore'

urlpatterns = [
    path('dept/<slug:dept_slug>/files/<int:file_id>/serve/', views.serve_file, name='serve_file'),
]
