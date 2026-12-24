from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('search/', views.search_view, name='search'),
    path('dept/<slug:dept_slug>/search/', views.search_view, name='dept_search'),
    path('portal/', views.org_dashboard, name='org_dashboard'),
    path('portal/org/settings/', views.org_settings_view, name='org_settings'),
    path('portal/org/users/', views.org_users_view, name='org_users'),
]
