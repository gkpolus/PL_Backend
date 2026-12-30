from django.db.models import Q
from rest_framework.permissions import SAFE_METHODS, BasePermission

from users.models import Permission


_METHOD_ACTION = {
    'GET': 'view',
    'HEAD': 'view',
    'OPTIONS': 'view',
    'POST': 'create',
    'PUT': 'edit',
    'PATCH': 'edit',
    'DELETE': 'delete',
}


def user_has_scripts_permission(user, action):
    if not user or not user.is_authenticated:
        return False
    if getattr(user, 'is_superuser', False):
        return True
    return Permission.objects.filter(
        page__name='scripts',
        permission_type__name=action,
    ).filter(
        Q(userrole__userprofile__user=user) | Q(userprofile__user=user)
    ).exists()


class HasSiteScriptsAccess(BasePermission):
    message = 'Нет права на управление скриптами сайта'

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        needed = _METHOD_ACTION.get(request.method, 'view')
        return user_has_scripts_permission(request.user, needed)


def user_can_edit_home_slides(user):
    if not user or not user.is_authenticated:
        return False
    if getattr(user, 'is_superuser', False):
        return True
    return Permission.objects.filter(
        page__name='seo',
        permission_type__name='edit',
    ).filter(
        Q(userrole__userprofile__user=user) | Q(userprofile__user=user)
    ).exists()


class HasHomeSlidesAccess(BasePermission):
    message = 'Нет права на управление баннерами главной'

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return user_can_edit_home_slides(request.user)
