from django.conf import settings
from django.db import models


class MCPRole(models.Model):
    name = models.CharField(max_length=120, unique=True, verbose_name='Название')
    description = models.TextField(blank=True, verbose_name='Описание')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Роль MCP'
        verbose_name_plural = 'Роли MCP'
        ordering = ['name']

    def __str__(self):
        return self.name


class MCPConnection(models.Model):
    name = models.CharField(max_length=160, verbose_name='Название')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='mcp_connections',
        verbose_name='Пользователь',
    )
    role = models.ForeignKey(
        MCPRole,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='connections',
        verbose_name='Роль',
    )
    is_active = models.BooleanField(default=True, verbose_name='Активно')
    max_objects = models.PositiveIntegerField(default=50, verbose_name='Лимит объектов на вызов')
    rate_limit_per_minute = models.PositiveIntegerField(default=60, verbose_name='Запросов в минуту')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Подключение MCP'
        verbose_name_plural = 'Подключения MCP'
        ordering = ['-id']

    def __str__(self):
        return self.name


class MCPGrant(models.Model):
    """Разрешение действия. Запрет действия хранится отдельным field-rule field='*'."""

    role = models.ForeignKey(
        MCPRole, null=True, blank=True, on_delete=models.CASCADE, related_name='grants',
    )
    connection = models.ForeignKey(
        MCPConnection, null=True, blank=True, on_delete=models.CASCADE, related_name='grants',
    )
    entity = models.CharField(max_length=64)
    action = models.CharField(max_length=32)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(role__isnull=False, connection__isnull=True)
                    | models.Q(role__isnull=True, connection__isnull=False)
                ),
                name='mcp_grant_exactly_one_owner',
            ),
            models.UniqueConstraint(
                fields=['role', 'entity', 'action'],
                condition=models.Q(role__isnull=False),
                name='uniq_mcp_role_grant',
            ),
            models.UniqueConstraint(
                fields=['connection', 'entity', 'action'],
                condition=models.Q(connection__isnull=False),
                name='uniq_mcp_connection_grant',
            ),
        ]


class MCPFieldRule(models.Model):
    EFFECT_ALLOW = 'allow'
    EFFECT_DENY = 'deny'
    EFFECTS = (
        (EFFECT_ALLOW, 'Разрешить'),
        (EFFECT_DENY, 'Запретить'),
    )

    role = models.ForeignKey(
        MCPRole, null=True, blank=True, on_delete=models.CASCADE, related_name='field_rules',
    )
    connection = models.ForeignKey(
        MCPConnection, null=True, blank=True, on_delete=models.CASCADE, related_name='field_rules',
    )
    entity = models.CharField(max_length=64)
    field = models.CharField(max_length=64)
    action = models.CharField(max_length=32)
    effect = models.CharField(max_length=8, choices=EFFECTS)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(role__isnull=False, connection__isnull=True)
                    | models.Q(role__isnull=True, connection__isnull=False)
                ),
                name='mcp_field_rule_exactly_one_owner',
            ),
            models.UniqueConstraint(
                fields=['role', 'entity', 'field', 'action', 'effect'],
                condition=models.Q(role__isnull=False),
                name='uniq_mcp_role_field_rule',
            ),
            models.UniqueConstraint(
                fields=['connection', 'entity', 'field', 'action', 'effect'],
                condition=models.Q(connection__isnull=False),
                name='uniq_mcp_connection_field_rule',
            ),
        ]


class MCPAccessToken(models.Model):
    KIND_MANUAL = 'manual'
    KIND_ACCESS = 'access'
    KIND_REFRESH = 'refresh'
    KINDS = (
        (KIND_MANUAL, 'Ручной'),
        (KIND_ACCESS, 'OAuth access'),
        (KIND_REFRESH, 'OAuth refresh'),
    )

    connection = models.ForeignKey(
        MCPConnection, on_delete=models.CASCADE, related_name='tokens',
    )
    token_hash = models.CharField(max_length=64, unique=True)
    prefix = models.CharField(max_length=16, db_index=True)
    kind = models.CharField(max_length=16, choices=KINDS, default=KIND_MANUAL)
    client_id = models.CharField(max_length=512, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-id']


class MCPOAuthClient(models.Model):
    client_id = models.CharField(max_length=512, unique=True)
    client_name = models.CharField(max_length=200, blank=True)
    redirect_uris = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)


class MCPOAuthCode(models.Model):
    code_hash = models.CharField(max_length=64, unique=True)
    connection = models.ForeignKey(MCPConnection, on_delete=models.CASCADE, related_name='oauth_codes')
    client_id = models.CharField(max_length=512)
    redirect_uri = models.CharField(max_length=500)
    code_challenge = models.CharField(max_length=128)
    scope = models.CharField(max_length=200, blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)


class MCPConnectionTool(models.Model):
    connection = models.ForeignKey(
        MCPConnection, on_delete=models.CASCADE, related_name='tool_overrides',
    )
    tool_name = models.CharField(max_length=80)
    enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['connection', 'tool_name'],
                name='uniq_mcp_connection_tool',
            ),
        ]


class MCPAuditLog(models.Model):
    RESULT_OK = 'ok'
    RESULT_ERROR = 'error'
    RESULT_DENIED = 'denied'
    RESULT_PARTIAL = 'partial'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='mcp_audit_logs',
    )
    connection = models.ForeignKey(
        MCPConnection,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='audit_logs',
    )
    tool_name = models.CharField(max_length=80, blank=True)
    entity = models.CharField(max_length=64, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    operation = models.CharField(max_length=32, blank=True)
    changes = models.JSONField(null=True, blank=True)
    result = models.CharField(max_length=16)
    error = models.TextField(blank=True)
    client_label = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-id']


class MCPPendingOperation(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_APPLIED = 'applied'
    STATUS_CANCELLED = 'cancelled'
    STATUS_EXPIRED = 'expired'
    STATUSES = (
        (STATUS_PENDING, 'Ожидает'),
        (STATUS_APPLIED, 'Применена'),
        (STATUS_CANCELLED, 'Отменена'),
        (STATUS_EXPIRED, 'Истекла'),
    )

    connection = models.ForeignKey(
        MCPConnection, on_delete=models.CASCADE, related_name='pending_operations',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='mcp_pending_operations',
    )
    tool_name = models.CharField(max_length=80)
    entity = models.CharField(max_length=64, blank=True)
    payload = models.JSONField()
    payload_hash = models.CharField(max_length=64)
    preview = models.JSONField()
    status = models.CharField(max_length=16, choices=STATUSES, default=STATUS_PENDING)
    expires_at = models.DateTimeField()
    applied_at = models.DateTimeField(null=True, blank=True)
    result = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']
