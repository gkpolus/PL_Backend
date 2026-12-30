from django.contrib import admin, messages
from django.contrib.auth import login as django_login
from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from users.models import CustomUser, UserTotp
from users.totp import (
    GENERIC_CODE_ERROR,
    TOO_MANY_ATTEMPTS_ERROR,
    confirm_totp_setup,
    get_or_create_pending_totp,
    reset_user_totp,
    setup_payload,
    verify_second_factor,
)

SESSION_PENDING_USER = 'admin_2fa_user_id'
SESSION_NEXT = 'admin_2fa_next'
SESSION_VERIFIED = 'admin_totp_verified'
SESSION_BACKUP_CODES = 'admin_2fa_backup_codes'
SESSION_FAILS = 'admin_2fa_fails'
MAX_FAILS = 5


def _pending_user(request):
    user_id = request.session.get(SESSION_PENDING_USER)
    if not user_id:
        return None
    return CustomUser.objects.filter(pk=user_id, is_active=True, is_staff=True).first()


def _clear_pending(request):
    for key in (SESSION_PENDING_USER, SESSION_NEXT, SESSION_BACKUP_CODES, SESSION_FAILS):
        request.session.pop(key, None)


def _admin_context(request, extra=None):
    context = admin.site.each_context(request)
    context.update({
        'title': 'Вход',
        'site_title': admin.site.site_title,
        'app_path': request.get_full_path(),
    })
    if extra:
        context.update(extra)
    return context


def _complete_admin_login(request, user):
    django_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    request.session[SESSION_VERIFIED] = True
    next_url = request.session.get(SESSION_NEXT) or reverse('admin:index')
    _clear_pending(request)
    return HttpResponseRedirect(next_url)


@never_cache
@login_not_required
@csrf_protect
def admin_login_2fa(request):
    if request.session.get(SESSION_BACKUP_CODES):
        return redirect('admin:login_2fa_backup')

    user = _pending_user(request)
    if user is None:
        return redirect('admin:login')

    totp = UserTotp.objects.filter(user=user).first()
    setup_required = not (totp and totp.is_confirmed)
    error = ''
    setup = {}

    if setup_required:
        pending, secret = get_or_create_pending_totp(user)
        totp = pending
        setup = setup_payload(user, secret)

    if request.method == 'POST':
        code = request.POST.get('code', '')
        fails = request.session.get(SESSION_FAILS, 0)
        if fails >= MAX_FAILS:
            _clear_pending(request)
            messages.error(request, TOO_MANY_ATTEMPTS_ERROR)
            return redirect('admin:login')

        if setup_required:
            backup_codes = confirm_totp_setup(totp, code)
            if backup_codes:
                request.session[SESSION_BACKUP_CODES] = backup_codes
                request.session[SESSION_FAILS] = 0
                return redirect('admin:login_2fa_backup')
        elif verify_second_factor(totp, code):
            return _complete_admin_login(request, user)

        fails += 1
        request.session[SESSION_FAILS] = fails
        error = TOO_MANY_ATTEMPTS_ERROR if fails >= MAX_FAILS else GENERIC_CODE_ERROR
        if fails >= MAX_FAILS:
            _clear_pending(request)
            messages.error(request, TOO_MANY_ATTEMPTS_ERROR)
            return redirect('admin:login')

    context = _admin_context(request, {
        'setup_required': setup_required,
        'error': error,
        'secret': setup.get('secret', ''),
        'qr_code': setup.get('qr_code', ''),
        'next': request.session.get(SESSION_NEXT, ''),
    })
    return TemplateResponse(request, 'admin/login_2fa.html', context)


@never_cache
@login_not_required
@csrf_protect
def admin_login_2fa_backup(request):
    user = _pending_user(request)
    backup_codes = request.session.get(SESSION_BACKUP_CODES) or []
    if user is None or not backup_codes:
        return redirect('admin:login')

    if request.method == 'POST':
        request.session.pop(SESSION_BACKUP_CODES, None)
        return _complete_admin_login(request, user)

    context = _admin_context(request, {
        'backup_codes': backup_codes,
        'title': 'Резервные коды',
    })
    return TemplateResponse(request, 'admin/login_2fa_backup.html', context)


def patch_admin_site():
    site = admin.site
    if getattr(site, '_polus_2fa_patched', False):
        return

    original_login = site.login
    original_has_permission = site.has_permission
    original_get_urls = site.get_urls
    original_logout = site.logout

    def has_permission(request):
        if not original_has_permission(request):
            return False
        return bool(request.session.get(SESSION_VERIFIED))

    def login(request, extra_context=None):
        if request.method == 'GET' and request.session.get(SESSION_PENDING_USER):
            return redirect('admin:login_2fa')

        if request.method == 'POST':
            form = site.login_form(request, data=request.POST)
            if form.is_valid():
                user = form.get_user()
                request.session[SESSION_PENDING_USER] = user.pk
                request.session[SESSION_NEXT] = (
                    request.POST.get('next')
                    or request.GET.get('next')
                    or reverse('admin:index')
                )
                request.session[SESSION_FAILS] = 0
                request.session.pop(SESSION_VERIFIED, None)
                request.session.pop(SESSION_BACKUP_CODES, None)
                return redirect('admin:login_2fa')

        return original_login(request, extra_context)

    def logout(request, extra_context=None):
        request.session.pop(SESSION_VERIFIED, None)
        _clear_pending(request)
        return original_logout(request, extra_context)

    def get_urls():
        custom = [
            path('login/2fa/', admin_login_2fa, name='login_2fa'),
            path('login/2fa/backup/', admin_login_2fa_backup, name='login_2fa_backup'),
        ]
        return custom + original_get_urls()

    site.has_permission = has_permission
    site.login = login
    site.logout = logout
    site.get_urls = get_urls
    site._polus_2fa_patched = True


def reset_totp_for_users(modeladmin, request, queryset):
    if not request.user.is_superuser:
        modeladmin.message_user(request, 'Сбросить 2FA может только суперпользователь.', level=messages.ERROR)
        return
    count = 0
    for user in queryset:
        reset_user_totp(user)
        count += 1
    modeladmin.message_user(request, f'2FA сброшена для пользователей: {count}.')


reset_totp_for_users.short_description = 'Сбросить 2FA'
