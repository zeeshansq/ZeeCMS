from django.urls import path
from . import views

app_name = 'departments'

urlpatterns = [
    # Public department portal
    path('dept/<slug:dept_slug>/', views.portal_home, name='portal_home'),
    path('dept/<slug:dept_slug>/p/<slug:page_slug>/', views.page_detail, name='page_detail'),
    path('dept/<slug:dept_slug>/news/', views.news_list, name='news_list'),
    path('dept/<slug:dept_slug>/news/<int:news_id>/', views.news_detail, name='news_detail'),
    path('dept/<slug:dept_slug>/files/', views.public_files, name='public_files'),

    # Strictly isolated Department Studio
    path('portal/<slug:dept_slug>/', views.studio_dashboard, name='studio_dashboard'),
    path('portal/<slug:dept_slug>/settings/', views.studio_settings, name='studio_settings'),
    path('portal/<slug:dept_slug>/pages/', views.studio_pages, name='studio_pages'),
    path('portal/<slug:dept_slug>/pages/<int:page_id>/editor/', views.page_editor, name='page_editor'),
    path('portal/<slug:dept_slug>/pages/<int:page_id>/save/', views.page_editor_save, name='page_editor_save'),
    path('portal/<slug:dept_slug>/pages/<int:page_id>/revisions/<int:rev_id>/restore/', views.page_revision_restore, name='page_revision_restore'),
    path('portal/<slug:dept_slug>/sections/save/', views.save_reusable_section, name='save_reusable_section'),
    path('portal/<slug:dept_slug>/nav/', views.studio_nav, name='studio_nav'),
    path('portal/<slug:dept_slug>/nav/reorder/', views.studio_nav_reorder, name='studio_nav_reorder'),
    path('portal/<slug:dept_slug>/news/', views.studio_news, name='studio_news'),
    path('portal/<slug:dept_slug>/files/', views.studio_files, name='studio_files'),
    path('portal/<slug:dept_slug>/api/files/', views.api_files_list, name='api_files_list'),
    path('portal/<slug:dept_slug>/api/files/upload/', views.api_files_upload, name='api_files_upload'),
]
