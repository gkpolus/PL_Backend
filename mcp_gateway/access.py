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


class HasMcpAdminPermission(BasePermission):
    """Админское право Page=mcp. Не связано с правами MCP-подключения."""

    message = 'Нет права на управление MCP'

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, 'is_superuser', False):
            return True
        needed = getattr(view, 'mcp_admin_action', None) or _METHOD_ACTION.get(request.method, 'view')
        return Permission.objects.filter(
            page__name='mcp',
            permission_type__name=needed,
        ).filter(
            Q(userrole__userprofile__user=user) | Q(userprofile__user=user)
        ).exists()


class MCPAdminAPIView:
    authentication_classes = [JWTAuthentication]
    permission_classes = [HasMcpAdminPermission]
