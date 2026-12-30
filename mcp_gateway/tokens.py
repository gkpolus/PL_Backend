import hashlib
import secrets
from datetime import timedelta

from django.utils import timezone

from mcp_gateway.models import MCPAccessToken


def hash_token(raw):
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def issue_token(connection, rotate=True, kind=MCPAccessToken.KIND_MANUAL, expires_at=None, client_id=''):
    prefix = secrets.token_hex(4)
    secret = secrets.token_urlsafe(32)
    raw = f'mcp_{prefix}_{secret}'
    if rotate and kind == MCPAccessToken.KIND_MANUAL:
        MCPAccessToken.objects.filter(
            connection=connection,
            revoked_at__isnull=True,
            kind=MCPAccessToken.KIND_MANUAL,
        ).update(revoked_at=timezone.now())
    MCPAccessToken.objects.create(
        connection=connection,
        token_hash=hash_token(raw),
        prefix=prefix,
        kind=kind,
        expires_at=expires_at,
        client_id=(client_id or '')[:512],
    )
    return raw


def revoke_tokens(connection):
    return MCPAccessToken.objects.filter(connection=connection, revoked_at__isnull=True).update(
        revoked_at=timezone.now(),
    )


def lookup_token(raw):
    if not raw or not raw.startswith('mcp_'):
        return None
    parts = raw.split('_', 2)
    if len(parts) != 3 or not parts[1] or not parts[2]:
        return None
    token = (
        MCPAccessToken.objects
        .select_related('connection', 'connection__user', 'connection__role')
        .filter(prefix=parts[1], revoked_at__isnull=True)
        .first()
    )
    if token is None or not secrets.compare_digest(token.token_hash, hash_token(raw)):
        return None
    return token


def resolve_token(raw):
    token = lookup_token(raw)
    if token is None:
        return None
    if token.kind == MCPAccessToken.KIND_REFRESH:
        return None
    now = timezone.now()
    if token.expires_at is not None and token.expires_at <= now:
        return None
    connection = token.connection
    if not connection.is_active:
        return None
    if token.last_used_at is None or now - token.last_used_at > timedelta(seconds=60):
        token.last_used_at = now
        token.save(update_fields=['last_used_at'])
        connection.last_used_at = now
        connection.save(update_fields=['last_used_at'])
    return token
