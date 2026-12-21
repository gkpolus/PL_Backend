"""
ASGI config for settings project.

Django serves the shop API. /mcp is the provider-agnostic MCP gateway.
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings.settings')

django_application = get_asgi_application()

from mcp_gateway.mcp_server import get_http_app, get_mcp  # noqa: E402


def _mcp_http():
    return get_http_app()


async def _mcp_lifespan(receive, send):
    server = get_mcp()
    started = False
    context = None
    while True:
        message = await receive()
        if message['type'] == 'lifespan.startup':
            context = server.session_manager.run()
            await context.__aenter__()
            started = True
            await send({'type': 'lifespan.startup.complete'})
        elif message['type'] == 'lifespan.shutdown':
            if started and context is not None:
                await context.__aexit__(None, None, None)
            await send({'type': 'lifespan.shutdown.complete'})
            return


async def application(scope, receive, send):
    if scope['type'] == 'lifespan':
        await _mcp_lifespan(receive, send)
        return
    if scope['type'] == 'http':
        path = scope.get('path') or ''
        if path == '/mcp' or path.startswith('/mcp/'):
            await _mcp_http()(scope, receive, send)
            return
    await django_application(scope, receive, send)
