from django.db.models import Q
from rest_framework.permissions import BasePermission
from rest_framework_simplejwt.authentication import JWTAuthentication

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


class HasBackupsAdminPermission(BasePermission):
    message = 'Нет права на управление бэкапами'

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, 'is_superuser', False):
            return True
        needed = getattr(view, 'backups_admin_action', None) or _METHOD_ACTION.get(request.method, 'view')
        return Permission.objects.filter(
            page__name='backups',
            permission_type__name=needed,
        ).filter(
            Q(userrole__userprofile__user=user) | Q(userprofile__user=user)
        ).exists()


class BackupsAdminAPIView:
    authentication_classes = [JWTAuthentication]
    permission_classes = [HasBackupsAdminPermission]
