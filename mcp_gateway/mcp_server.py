"""Streamable HTTP MCP endpoint.

The gateway authenticates a connection token. It does not record or trust
which model vendor opened the session.
"""

import json

from asgiref.sync import sync_to_async
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from mcp_gateway.context import CallContext, current_call
from mcp_gateway.rate import allow_request
from mcp_gateway.tokens import resolve_token
from mcp_gateway.tools import register_tools

_mcp = None
_app = None


def get_mcp():
    global _mcp, _app
    if _mcp is None:
        _mcp = FastMCP(
            'GK POLUS',
            instructions=(
                'Магазин GK POLUS. Выполняй только то, что разрешено токену. '
                'Удаление и массовые изменения сначала готовь, затем подтверждай operations_apply. '
                'Не проси и не передавай токен повторно.'
            ),
            stateless_http=True,
            json_response=True,
            streamable_http_path='/mcp',
            max_request_body_size=8 * 1024 * 1024,
            transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        )
        register_tools(_mcp)
        _app = _mcp.streamable_http_app()
    return _mcp


def get_http_app():
    get_mcp()
    return _BearerMiddleware(_app)


class _BearerMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get('type') != 'http':
            await self.app(scope, receive, send)
            return
        headers = {key.decode('latin1').lower(): value.decode('latin1') for key, value in scope.get('headers') or []}
        length = headers.get('content-length')
        if length:
            try:
                if int(length) > 8 * 1024 * 1024:
                    await _json(send, 413, {'ok': False, 'error': 'Слишком большой запрос'})
                    return
            except ValueError:
                await _json(send, 400, {'ok': False, 'error': 'Некорректный размер запроса'})
                return
        raw = ''
        authorization = headers.get('authorization', '')
        if authorization.lower().startswith('bearer '):
            raw = authorization[7:].strip()
        token = await sync_to_async(resolve_token)(raw)
        if token is None:
            origin = _origin(headers)
            metadata = f'{origin}/.well-known/oauth-protected-resource/mcp'
            await _json(
                send, 401,
                {'ok': False, 'error': 'Нужен действующий Bearer-токен подключения'},
                extra=[(b'www-authenticate', f'Bearer realm="mcp", resource_metadata="{metadata}"'.encode('ascii'))],
            )
            return
        allowed = await sync_to_async(allow_request)(token.connection)
        if not allowed:
            await _json(send, 429, {'ok': False, 'error': 'Превышен лимит запросов подключения'})
            return
        current_call.set(CallContext(token.connection, headers.get('user-agent', '')))
        try:
            await self.app(scope, receive, send)
        finally:
            current_call.set(None)


def _origin(headers):
    proto = (headers.get('x-forwarded-proto') or '').split(',')[0].strip()
    host = (headers.get('x-forwarded-host') or headers.get('host') or '').split(',')[0].strip()
    if proto not in ('http', 'https'):
        proto = 'http' if host.startswith('localhost') or host.startswith('127.0.0.1') else 'https'
    return f'{proto}://{host}'


async def _json(send, status, payload, extra=None):
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    headers = [
        (b'content-type', b'application/json; charset=utf-8'),
        (b'content-length', str(len(body)).encode('ascii')),
    ]
    if extra:
        headers.extend(extra)
    await send({
        'type': 'http.response.start',
        'status': status,
        'headers': headers,
    })
    await send({'type': 'http.response.body', 'body': body})
