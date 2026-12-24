from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('portal/', views.org_dashboard, name='org_dashboard'),
    path('portal/org/settings/', views.org_settings_view, name='org_settings'),
]
