from django.contrib import messages
from django.contrib.auth import update_session_auth_hash, views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import path
from apps.accounts.models import UserProfile
from apps.accounts.permissions import get_user_profile, is_org_admin
from apps.audit.utils import log_audit
from apps.core.security import validate_image_upload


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


@login_required
def profile_view(request):
    """Self-service profile editor and secure password change for any logged-in user."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    pw_form = PasswordChangeForm(user=request.user)

    if request.method == 'POST':
        action = request.POST.get('action', 'update_profile')
        if action == 'update_profile':
            request.user.first_name = request.POST.get('first_name', '').strip()
            request.user.last_name = request.POST.get('last_name', '').strip()
            request.user.email = request.POST.get('email', '').strip()
            request.user.save(update_fields=['first_name', 'last_name', 'email'])

            profile.job_title = request.POST.get('job_title', '').strip()
            profile.employee_id = request.POST.get('employee_id', '').strip()
            profile.phone = request.POST.get('phone', '').strip()
            profile.office_location = request.POST.get('office_location', '').strip()
            profile.bio = request.POST.get('bio', '').strip()

            try:
                if request.POST.get('clear_avatar') == 'on':
                    profile.avatar.delete(save=False)
                    profile.avatar = None
                elif 'avatar' in request.FILES:
                    validate_image_upload(request.FILES['avatar'])
                    profile.avatar = request.FILES['avatar']
            except ValidationError as exc:
                messages.error(request, str(exc.message))
                return redirect('profile')

            profile.save()
            log_audit(request, 'user.profile.update', 'User', request.user.username, department=profile.department)
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile')

        elif action == 'change_password':
            pw_form = PasswordChangeForm(user=request.user, data=request.POST)
            if pw_form.is_valid():
                user = pw_form.save()
                update_session_auth_hash(request, user)
                log_audit(request, 'user.password.change', 'User', request.user.username, department=profile.department)
                messages.success(request, 'Your password has been changed successfully.')
                return redirect('profile')
            else:
                messages.error(request, 'Please correct the password errors below.')

    return render(request, 'accounts/profile.html', {
        'profile': profile,
        'pw_form': pw_form,
    })


urlpatterns = [
    path('login/', CustomLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('redirect/', portal_redirect, name='portal_redirect'),
    path('profile/', profile_view, name='profile'),
]
