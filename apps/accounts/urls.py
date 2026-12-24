from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import path
from apps.accounts.permissions import get_user_profile, is_org_admin
from apps.departments.models import Department


class CustomLoginView(auth_views.LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True


@login_required
def portal_redirect(request):
    """Routes users strictly to their allowed workspace."""
    if is_org_admin(request.user):
        return redirect('core:org_dashboard')
    profile = get_user_profile(request.user)
    if profile and profile.department:
        return redirect('departments:studio_dashboard', dept_slug=profile.department.slug)
    messages.warning(request, 'Your account is not assigned to any department portal yet.')
    return redirect('core:home')


urlpatterns = [
    path('login/', CustomLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('redirect/', portal_redirect, name='portal_redirect'),
]
