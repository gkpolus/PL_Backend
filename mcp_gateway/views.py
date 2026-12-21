from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from mcp_gateway.access import HasMcpAdminPermission
from mcp_gateway.models import (
    MCPAuditLog,
    MCPConnection,
    MCPConnectionTool,
    MCPPendingOperation,
    MCPRole,
)
from mcp_gateway.registry import TOOLS, catalog_payload
from mcp_gateway.rules import replace_owner_rules
from mcp_gateway.services.common import mark_expired_if_needed
from mcp_gateway.tokens import issue_token, revoke_tokens
from rest_framework_simplejwt.authentication import JWTAuthentication

User = get_user_model()


class MCPAdminView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [HasMcpAdminPermission]


def _connection_payload(connection, include_rules=False):
    data = {
        'id': connection.id,
        'name': connection.name,
        'is_active': connection.is_active,
        'max_objects': connection.max_objects,
        'rate_limit_per_minute': connection.rate_limit_per_minute,
        'user': {
            'id': connection.user_id,
            'email': connection.user.email,
            'phone': connection.user.phone,
            'first_name': connection.user.first_name,
            'last_name': connection.user.last_name,
        },
        'role': None if connection.role_id is None else {
            'id': connection.role_id,
            'name': connection.role.name,
        },
        'last_used_at': connection.last_used_at.isoformat() if connection.last_used_at else None,
        'created_at': connection.created_at.isoformat(),
        'has_active_token': connection.tokens.filter(revoked_at__isnull=True).exists(),
    }
    if include_rules:
        data['grants'] = [
            {'entity': row.entity, 'action': row.action}
            for row in connection.grants.all()
        ]
        data['field_rules'] = [
            {'entity': row.entity, 'field': row.field, 'action': row.action, 'effect': row.effect}
            for row in connection.field_rules.all()
        ]
        data['tools'] = [
            {'name': row.tool_name, 'enabled': row.enabled}
            for row in connection.tool_overrides.all()
        ]
    return data


def _role_payload(role, include_rules=False):
    data = {
        'id': role.id,
        'name': role.name,
        'description': role.description,
        'connections': role.connections.count() if include_rules else None,
    }
    if include_rules:
        data['grants'] = [
            {'entity': row.entity, 'action': row.action}
            for row in role.grants.all()
        ]
        data['field_rules'] = [
            {'entity': row.entity, 'field': row.field, 'action': row.action, 'effect': row.effect}
            for row in role.field_rules.all()
        ]
    return data


def _limit(value, default, ceiling):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(1, min(number, ceiling))


class OverviewView(MCPAdminView):
    mcp_admin_action = 'view'

    def get(self, request):
        recent = [
            {
                'id': row.id,
                'created_at': row.created_at.isoformat(),
                'tool_name': row.tool_name,
                'entity': row.entity,
                'operation': row.operation,
                'result': row.result,
                'connection_id': row.connection_id,
                'user_id': row.user_id,
                'error': row.error,
            }
            for row in MCPAuditLog.objects.all()[:12]
        ]
        return Response({
            'connections_active': MCPConnection.objects.filter(is_active=True).count(),
            'connections_total': MCPConnection.objects.count(),
            'users_with_access': MCPConnection.objects.values('user_id').distinct().count(),
            'operations': MCPAuditLog.objects.count(),
            'errors': MCPAuditLog.objects.filter(result__in=['error', 'denied']).count(),
            'pending': MCPPendingOperation.objects.filter(
                status=MCPPendingOperation.STATUS_PENDING,
                expires_at__gt=timezone.now(),
            ).count(),
            'recent': recent,
            'gateway': {
                'ok': True,
                'path': '/mcp',
                'transport': 'streamable-http',
                'auth': 'bearer или OAuth',
            },
        })


class ConnectionListView(MCPAdminView):
    def get(self, request):
        rows = MCPConnection.objects.select_related('user', 'role').all()
        return Response([_connection_payload(row) for row in rows])

    def post(self, request):
        name = (request.data.get('name') or '').strip()
        user_id = request.data.get('user_id')
        if not name or not user_id:
            return Response({'detail': 'Нужны name и user_id'}, status=400)
        user = get_object_or_404(User, pk=user_id)
        role = None
        if request.data.get('role_id'):
            role = get_object_or_404(MCPRole, pk=request.data.get('role_id'))
        connection = MCPConnection.objects.create(
            name=name,
            user=user,
            role=role,
            is_active=bool(request.data.get('is_active', True)),
            max_objects=_limit(request.data.get('max_objects'), 50, 500),
            rate_limit_per_minute=_limit(request.data.get('rate_limit_per_minute'), 60, 600),
        )
        payload = _connection_payload(connection)
        if request.data.get('issue_token'):
            payload['token'] = issue_token(connection)
        return Response(payload, status=201)


class ConnectionDetailView(MCPAdminView):
    def get(self, request, pk):
        connection = get_object_or_404(
            MCPConnection.objects.select_related('user', 'role'),
            pk=pk,
        )
        return Response(_connection_payload(connection, include_rules=True))

    def patch(self, request, pk):
        connection = get_object_or_404(MCPConnection.objects.select_related('user', 'role'), pk=pk)
        if 'name' in request.data:
            connection.name = (request.data.get('name') or '').strip() or connection.name
        if 'is_active' in request.data:
            connection.is_active = bool(request.data.get('is_active'))
        if 'max_objects' in request.data:
            connection.max_objects = _limit(request.data.get('max_objects'), connection.max_objects, 500)
        if 'rate_limit_per_minute' in request.data:
            connection.rate_limit_per_minute = _limit(
                request.data.get('rate_limit_per_minute'), connection.rate_limit_per_minute, 600,
            )
        if 'user_id' in request.data:
            connection.user = get_object_or_404(User, pk=request.data.get('user_id'))
        if 'role_id' in request.data:
            role_id = request.data.get('role_id')
            connection.role = None if not role_id else get_object_or_404(MCPRole, pk=role_id)
        connection.save()
        return Response(_connection_payload(connection, include_rules=True))

    def delete(self, request, pk):
        connection = get_object_or_404(MCPConnection, pk=pk)
        revoke_tokens(connection)
        connection.delete()
        return Response(status=204)


class ConnectionTokenView(MCPAdminView):
    mcp_admin_action = 'edit'

    def post(self, request, pk):
        connection = get_object_or_404(MCPConnection, pk=pk)
        raw = issue_token(connection, rotate=True)
        return Response({'token': raw, 'connection_id': connection.id})


class ConnectionTokenRevokeView(MCPAdminView):
    mcp_admin_action = 'edit'

    def post(self, request, pk):
        connection = get_object_or_404(MCPConnection, pk=pk)
        revoke_tokens(connection)
        return Response({'ok': True})


class ConnectionRulesView(MCPAdminView):
    mcp_admin_action = 'edit'

    def put(self, request, pk):
        connection = get_object_or_404(MCPConnection, pk=pk)
        try:
            replace_owner_rules(
                connection,
                request.data.get('grants') or [],
                request.data.get('field_rules') or [],
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=400)
        connection = get_object_or_404(MCPConnection.objects.select_related('user', 'role'), pk=pk)
        return Response(_connection_payload(connection, include_rules=True))


class ConnectionToolsView(MCPAdminView):
    mcp_admin_action = 'edit'

    def put(self, request, pk):
        connection = get_object_or_404(MCPConnection, pk=pk)
        known = {tool['name'] for tool in TOOLS}
        rows = request.data.get('tools') or []
        if not isinstance(rows, list):
            return Response({'detail': 'tools должен быть списком'}, status=400)
        for row in rows:
            name = row.get('name')
            if name not in known:
                return Response({'detail': f'Неизвестный инструмент {name}'}, status=400)
            MCPConnectionTool.objects.update_or_create(
                connection=connection,
                tool_name=name,
                defaults={'enabled': bool(row.get('enabled', True))},
            )
        return Response(_connection_payload(
            get_object_or_404(MCPConnection.objects.select_related('user', 'role'), pk=pk),
            include_rules=True,
        ))


class RoleListView(MCPAdminView):
    def get(self, request):
        roles = MCPRole.objects.annotate(connection_count=Count('connections'))
        return Response([
            {
                'id': role.id,
                'name': role.name,
                'description': role.description,
                'connections': role.connection_count,
            }
            for role in roles
        ])

    def post(self, request):
        name = (request.data.get('name') or '').strip()
        if not name:
            return Response({'detail': 'Нужно название роли'}, status=400)
        if MCPRole.objects.filter(name=name).exists():
            return Response({'detail': 'Роль с таким названием уже есть'}, status=400)
        role = MCPRole.objects.create(name=name, description=request.data.get('description') or '')
        try:
            replace_owner_rules(role, request.data.get('grants') or [], request.data.get('field_rules') or [])
        except ValueError as exc:
            role.delete()
            return Response({'detail': str(exc)}, status=400)
        return Response(_role_payload(role, include_rules=True), status=201)


class RoleDetailView(MCPAdminView):
    def get(self, request, pk):
        role = get_object_or_404(MCPRole, pk=pk)
        return Response(_role_payload(role, include_rules=True))

    def patch(self, request, pk):
        role = get_object_or_404(MCPRole, pk=pk)
        if 'name' in request.data:
            name = (request.data.get('name') or '').strip()
            if not name:
                return Response({'detail': 'Нужно название роли'}, status=400)
            role.name = name
        if 'description' in request.data:
            role.description = request.data.get('description') or ''
        role.save()
        if 'grants' in request.data or 'field_rules' in request.data:
            try:
                replace_owner_rules(
                    role,
                    request.data.get('grants') if 'grants' in request.data else [
                        {'entity': row.entity, 'action': row.action} for row in role.grants.all()
                    ],
                    request.data.get('field_rules') if 'field_rules' in request.data else [
                        {'entity': row.entity, 'field': row.field, 'action': row.action, 'effect': row.effect}
                        for row in role.field_rules.all()
                    ],
                )
            except ValueError as exc:
                return Response({'detail': str(exc)}, status=400)
        return Response(_role_payload(role, include_rules=True))

    def delete(self, request, pk):
        role = get_object_or_404(MCPRole, pk=pk)
        if role.connections.exists():
            return Response({'detail': 'Роль назначена подключениям'}, status=400)
        role.delete()
        return Response(status=204)


class CatalogView(MCPAdminView):
    mcp_admin_action = 'view'

    def get(self, request):
        return Response(catalog_payload())


class ToolListView(MCPAdminView):
    mcp_admin_action = 'view'

    def get(self, request):
        enabled = {}
        connection_id = request.query_params.get('connection')
        if connection_id:
            enabled = {
                row.tool_name: row.enabled
                for row in MCPConnectionTool.objects.filter(connection_id=connection_id)
            }
        return Response([
            {**tool, 'enabled': enabled.get(tool['name'], True)}
            for tool in TOOLS
        ])


class AuditListView(MCPAdminView):
    mcp_admin_action = 'view'

    def get(self, request):
        qs = MCPAuditLog.objects.all()
        if request.query_params.get('user'):
            qs = qs.filter(user_id=request.query_params.get('user'))
        if request.query_params.get('connection'):
            qs = qs.filter(connection_id=request.query_params.get('connection'))
        if request.query_params.get('tool'):
            qs = qs.filter(tool_name=request.query_params.get('tool'))
        if request.query_params.get('entity'):
            qs = qs.filter(entity=request.query_params.get('entity'))
        if request.query_params.get('operation'):
            qs = qs.filter(operation=request.query_params.get('operation'))
        if request.query_params.get('result'):
            qs = qs.filter(result=request.query_params.get('result'))
        if request.query_params.get('date_from'):
            qs = qs.filter(created_at__gte=request.query_params.get('date_from'))
        if request.query_params.get('date_to'):
            qs = qs.filter(created_at__lte=request.query_params.get('date_to'))
        try:
            page = max(int(request.query_params.get('page') or 1), 1)
        except ValueError:
            page = 1
        size = 50
        total = qs.count()
        offset = (page - 1) * size
        items = [
            {
                'id': row.id,
                'created_at': row.created_at.isoformat(),
                'user_id': row.user_id,
                'connection_id': row.connection_id,
                'tool_name': row.tool_name,
                'entity': row.entity,
                'object_id': row.object_id,
                'operation': row.operation,
                'result': row.result,
                'error': row.error,
                'client_label': row.client_label,
            }
            for row in qs[offset:offset + size]
        ]
        return Response({'total': total, 'page': page, 'items': items})


class AuditDetailView(MCPAdminView):
    mcp_admin_action = 'view'

    def get(self, request, pk):
        row = get_object_or_404(MCPAuditLog, pk=pk)
        return Response({
            'id': row.id,
            'created_at': row.created_at.isoformat(),
            'user_id': row.user_id,
            'connection_id': row.connection_id,
            'tool_name': row.tool_name,
            'entity': row.entity,
            'object_id': row.object_id,
            'operation': row.operation,
            'result': row.result,
            'error': row.error,
            'client_label': row.client_label,
            'changes': row.changes,
        })


class OperationListView(MCPAdminView):
    mcp_admin_action = 'view'

    def get(self, request):
        qs = MCPPendingOperation.objects.select_related('connection').all()
        if request.query_params.get('connection'):
            qs = qs.filter(connection_id=request.query_params.get('connection'))
        if request.query_params.get('status'):
            qs = qs.filter(status=request.query_params.get('status'))
        items = []
        for row in qs[:100]:
            mark_expired_if_needed(row)
            items.append({
                'id': row.id,
                'connection_id': row.connection_id,
                'connection_name': row.connection.name,
                'tool_name': row.tool_name,
                'entity': row.entity,
                'status': row.status,
                'expires_at': row.expires_at.isoformat(),
                'created_at': row.created_at.isoformat(),
                'preview': row.preview,
            })
        return Response(items)


class OperationCancelView(MCPAdminView):
    mcp_admin_action = 'edit'

    def post(self, request, pk):
        operation = get_object_or_404(MCPPendingOperation, pk=pk)
        operation = mark_expired_if_needed(operation)
        if operation.status != MCPPendingOperation.STATUS_PENDING:
            return Response({'detail': f'Статус: {operation.status}'}, status=400)
        operation.status = MCPPendingOperation.STATUS_CANCELLED
        operation.save(update_fields=['status'])
        return Response({'ok': True, 'status': operation.status})


class MCPUserSearchView(MCPAdminView):
    mcp_admin_action = 'view'

    def get(self, request):
        query = (request.query_params.get('q') or '').strip()
        qs = User.objects.all().order_by('-id')
        if query:
            qs = qs.filter(
                Q(email__icontains=query)
                | Q(phone__icontains=query)
                | Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
            )
        return Response([
            {
                'id': user.id,
                'email': user.email,
                'phone': user.phone,
                'first_name': user.first_name,
                'last_name': user.last_name,
            }
            for user in qs[:20]
        ])
