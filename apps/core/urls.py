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
    path('portal/org/home-editor/', views.org_home_editor, name='org_home_editor'),
    path('portal/org/home-editor/save/', views.org_home_editor_save, name='org_home_editor_save'),
    path('portal/org/home-editor/reset/', views.org_home_editor_reset, name='org_home_editor_reset'),
]
