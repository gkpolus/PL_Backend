"""OAuth 2.0 for MCP clients that cannot send a pasted bearer token.

ChatGPT's custom connector only offers OAuth. The issued access token is still
an MCP connection token: the model does not gain the admin user's rights.
"""

import base64
import hashlib
import json
import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.html import escape
from django.views.decorators.csrf import csrf_exempt

from mcp_gateway.models import MCPAccessToken, MCPConnection, MCPOAuthClient, MCPOAuthCode
from mcp_gateway.tokens import hash_token, issue_token, lookup_token
from users.models import CustomUser, Permission
from django.db.models import Q

logger = logging.getLogger(__name__)

ACCESS_TTL = timedelta(hours=1)
REFRESH_TTL = timedelta(days=30)
CODE_TTL = timedelta(minutes=5)
ALLOWED_HOST_SUFFIXES = (
    'chatgpt.com',
    'openai.com',
    'claude.ai',
    'claude.com',
    'anthropic.com',
)


def public_origin(request):
    proto = (request.META.get('HTTP_X_FORWARDED_PROTO') or '').split(',')[0].strip()
    if proto not in ('http', 'https'):
        proto = 'https' if request.is_secure() else 'http'
    host = request.get_host()
    return f'{proto}://{host}'


def resource_metadata_url(origin):
    return f'{origin}/.well-known/oauth-protected-resource/mcp'


def www_authenticate(origin):
    return f'Bearer realm="mcp", resource_metadata="{resource_metadata_url(origin)}"'


def _cors(response):
    response['Access-Control-Allow-Origin'] = '*'
    response['Access-Control-Allow-Headers'] = 'Authorization, Content-Type'
    response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    return response


def _json(payload, status=200):
    return _cors(JsonResponse(payload, status=status))


def _host_allowed(hostname):
    host = (hostname or '').lower()
    if host in ('localhost', '127.0.0.1'):
        return True
    return any(host == suffix or host.endswith('.' + suffix) for suffix in ALLOWED_HOST_SUFFIXES)


def redirect_uri_allowed(uri):
    parsed = urlparse(uri or '')
    if parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1'):
        return True
    if parsed.scheme != 'https' or not parsed.hostname:
        return False
    return _host_allowed(parsed.hostname)


def protected_resource(request):
    if request.method == 'OPTIONS':
        return _json({})
    origin = public_origin(request)
    return _json({
        'resource': f'{origin}/mcp',
        'authorization_servers': [origin],
        'bearer_methods_supported': ['header'],
        'scopes_supported': ['mcp'],
    })


def authorization_server(request):
    if request.method == 'OPTIONS':
        return _json({})
    origin = public_origin(request)
    return _json({
        'issuer': origin,
        'authorization_endpoint': f'{origin}/oauth/authorize',
        'token_endpoint': f'{origin}/oauth/token',
        'registration_endpoint': f'{origin}/oauth/register',
        'response_types_supported': ['code'],
        'grant_types_supported': ['authorization_code', 'refresh_token'],
        'code_challenge_methods_supported': ['S256'],
        'token_endpoint_auth_methods_supported': ['none'],
        'scopes_supported': ['mcp'],
        'client_id_metadata_document_supported': True,
    })


@csrf_exempt
def register(request):
    if request.method == 'OPTIONS':
        return _json({})
    if request.method != 'POST':
        return _json({'error': 'invalid_request'}, 405)
    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except json.JSONDecodeError:
        return _json({'error': 'invalid_request', 'error_description': 'JSON'}, 400)
    redirects = payload.get('redirect_uris') or []
    if not isinstance(redirects, list) or not redirects or not all(redirect_uri_allowed(uri) for uri in redirects):
        return _json({'error': 'invalid_redirect_uri'}, 400)
    client = MCPOAuthClient.objects.create(
        client_id='mcp_client_' + secrets.token_urlsafe(18),
        client_name=str(payload.get('client_name') or '')[:200],
        redirect_uris=redirects,
    )
    return _json({
        'client_id': client.client_id,
        'client_name': client.client_name,
        'redirect_uris': client.redirect_uris,
        'grant_types': ['authorization_code', 'refresh_token'],
        'response_types': ['code'],
        'token_endpoint_auth_method': 'none',
    }, 201)


def _known_client(client_id, redirect_uri):
    if not client_id or not redirect_uri_allowed(redirect_uri):
        return False
    stored = MCPOAuthClient.objects.filter(client_id=client_id).first()
    if stored is not None:
        return redirect_uri in (stored.redirect_uris or [])
    return _cimd_allows(client_id, redirect_uri)


def _trusted_suffix(hostname):
    host = (hostname or '').lower()
    for suffix in ALLOWED_HOST_SUFFIXES:
        if host == suffix or host.endswith('.' + suffix):
            return suffix
    return None


def _fetch_cimd(client_id):
    req = Request(client_id, headers={'Accept': 'application/json', 'User-Agent': 'gk-polus-mcp'})
    with urlopen(req, timeout=5) as response:
        return json.loads(response.read(65536).decode('utf-8'))


def _cimd_allows(client_id, redirect_uri):
    parsed = urlparse(client_id)
    target = urlparse(redirect_uri)
    if parsed.scheme != 'https' or not _host_allowed(parsed.hostname):
        return False
    if target.scheme != 'https' or not _host_allowed(target.hostname):
        return False
    try:
        document = _fetch_cimd(client_id)
    except Exception as exc:
        logger.warning('MCP OAuth: metadata клиента недоступна (%s)', exc)
        document = None
    if document is not None:
        declared = document.get('client_id')
        if declared and declared != client_id:
            return False
        redirects = document.get('redirect_uris') or []
        if redirect_uri not in redirects:
            return False
        name = str(document.get('client_name') or '')[:200]
        uris = redirects
    else:
        # Контейнер часто не открывает chatgpt.com. Код всё равно уходит только на тот же разрешённый хост.
        if _trusted_suffix(parsed.hostname) != _trusted_suffix(target.hostname):
            return False
        name = 'ChatGPT'
        uris = [redirect_uri]
    MCPOAuthClient.objects.get_or_create(
        client_id=client_id[:512],
        defaults={'client_name': name, 'redirect_uris': uris},
    )
    return True


def _pkce_ok(verifier, challenge):
    if not verifier or not challenge:
        return False
    digest = hashlib.sha256(verifier.encode('ascii')).digest()
    encoded = base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')
    return secrets.compare_digest(encoded, challenge)


def _pending(request):
    return request.session.get('mcp_oauth') or {}


def _session_user(request):
    user_id = request.session.get('mcp_oauth_user_id')
    if not user_id:
        return None
    return CustomUser.objects.filter(pk=user_id, is_active=True).first()


def _can_grant(user, connection):
    if user.is_superuser or connection.user_id == user.id:
        return True
    return Permission.objects.filter(
        page__name='mcp',
        permission_type__name__in=('view', 'edit'),
    ).filter(
        Q(userrole__userprofile__user=user) | Q(userprofile__user=user)
    ).exists()


def _grantable(user):
    rows = MCPConnection.objects.filter(is_active=True).select_related('role')
    return [row for row in rows if _can_grant(user, row)]


def authorize(request):
    if request.method == 'GET':
        params = {
            'client_id': request.GET.get('client_id', ''),
            'redirect_uri': request.GET.get('redirect_uri', ''),
            'state': request.GET.get('state', ''),
            'code_challenge': request.GET.get('code_challenge', ''),
            'code_challenge_method': request.GET.get('code_challenge_method', ''),
            'scope': request.GET.get('scope', 'mcp'),
            'response_type': request.GET.get('response_type', ''),
        }
        if params['response_type'] != 'code' or params['code_challenge_method'] not in ('', 'S256') or not params['code_challenge']:
            return HttpResponse('Нужны response_type=code и PKCE S256.', status=400)
        if not _known_client(params['client_id'], params['redirect_uri']):
            return HttpResponse('Клиент или адрес возврата не разрешён.', status=400)
        request.session['mcp_oauth'] = params
        return _page(request, _session_user(request), '')

    if request.method != 'POST':
        return HttpResponse(status=405)
    params = _pending(request)
    if not params:
        return HttpResponse('Сессия авторизации истекла. Начните подключение заново.', status=400)
    action = request.POST.get('action')
    if action == 'login':
        login = (request.POST.get('login') or '').strip()
        password = request.POST.get('password') or ''
        user = CustomUser.objects.filter(phone=login).first() or CustomUser.objects.filter(email__iexact=login).first()
        if user is None or not user.is_active or not user.check_password(password):
            return _page(request, None, 'Неверный логин или пароль.')
        request.session['mcp_oauth_user_id'] = user.id
        return _page(request, user, '')
    if action == 'deny':
        return _redirect_error(params, 'access_denied', 'Пользователь отменил доступ')
    if action == 'approve':
        user = _session_user(request)
        if user is None:
            return _page(request, None, 'Сначала войдите.')
        connection = MCPConnection.objects.filter(pk=request.POST.get('connection_id'), is_active=True).first()
        if connection is None or not _can_grant(user, connection):
            return _page(request, user, 'Это подключение нельзя выдать.')
        raw_code = secrets.token_urlsafe(32)
        MCPOAuthCode.objects.create(
            code_hash=hash_token(raw_code),
            connection=connection,
            client_id=params['client_id'][:512],
            redirect_uri=params['redirect_uri'],
            code_challenge=params['code_challenge'],
            scope=(params.get('scope') or 'mcp')[:200],
            expires_at=timezone.now() + CODE_TTL,
        )
        query = {'code': raw_code}
        if params.get('state'):
            query['state'] = params['state']
        return HttpResponse(status=302, headers={'Location': _append_query(params['redirect_uri'], query)})
    return HttpResponse(status=400)


def _append_query(uri, query):
    return uri + ('&' if '?' in uri else '?') + urlencode(query)


def _redirect_error(params, error, description=''):
    redirect_uri = (params or {}).get('redirect_uri') or ''
    if not redirect_uri_allowed(redirect_uri):
        return HttpResponse('Доступ отменён. Закройте вкладку и вернитесь в ChatGPT.', status=400)
    query = {'error': error, 'error_description': description}
    if params.get('state'):
        query['state'] = params['state']
    return HttpResponse(status=302, headers={'Location': _append_query(redirect_uri, query)})


def _page(request, user, error):
    message = f'<p class="error">{escape(error)}</p>' if error else ''
    csrf = escape(get_token(request))
    cancel = f'''
      <form method="post" class="actions secondary">
        <input type="hidden" name="csrfmiddlewaretoken" value="{csrf}">
        <button class="btn ghost" name="action" value="deny" type="submit">Отмена и назад в ChatGPT</button>
      </form>'''
    if user is None:
        body = f'''
        <p class="brand">ГК ПОЛЮС</p>
        <h1>Вход для подключения ИИ</h1>
        {message}
        <p class="lead">Войдите пользователем магазина. Модель получит только выбранное MCP-подключение, не всю админку.</p>
        <form method="post" class="stack">
          <input type="hidden" name="csrfmiddlewaretoken" value="{csrf}">
          <label>Телефон или почта<input name="login" autocomplete="username" required></label>
          <label>Пароль<input name="password" type="password" autocomplete="current-password" required></label>
          <div class="actions">
            <button class="btn primary" name="action" value="login" type="submit">Войти</button>
          </div>
        </form>
        {cancel}'''
    else:
        grantable = _grantable(user)
        if grantable:
            options = ''.join(
                f'<label class="choice"><input type="radio" name="connection_id" value="{row.id}" required>'
                f'<span>{escape(row.name)}'
                f'<small>{escape(row.role.name if row.role_id else "без роли")}</small></span></label>'
                for row in grantable
            )
            form = f'''
            <form method="post" class="stack">
              <input type="hidden" name="csrfmiddlewaretoken" value="{csrf}">
              <div class="choices">{options}</div>
              <div class="actions">
                <button class="btn primary" name="action" value="approve" type="submit">Разрешить</button>
              </div>
            </form>'''
        else:
            form = '''
            <div class="empty">
              <p>Нет активного MCP-подключения для этого пользователя.</p>
              <p>Откройте админку магазина → <b>AI-интеграции → Подключения</b>, создайте подключение на этого пользователя, затем снова добавьте сервер в ChatGPT.</p>
            </div>'''
        body = f'''
        <p class="brand">ГК ПОЛЮС</p>
        <h1>Разрешить доступ</h1>
        {message}
        <p class="lead"><b>{escape(user.email or user.phone or "")}</b> подтверждает доступ ChatGPT к одному MCP-подключению.</p>
        {form}
        {cancel}'''
    html = f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ГК ПОЛЮС: доступ для ИИ</title>
    <style>
      :root {{
        --bg: #f3f1ec;
        --card: #ffffff;
        --ink: #1a1a1a;
        --muted: #5f5a54;
        --line: #e4dfd6;
        --accent: #1f4d3a;
        --accent-ink: #ffffff;
        --danger: #8a1f1f;
      }}
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0;
        min-height: 100vh;
        font: 16px/1.5 "Segoe UI", "Helvetica Neue", Arial, sans-serif;
        color: var(--ink);
        background:
          radial-gradient(circle at top left, #dfe8e2 0, transparent 40%),
          linear-gradient(180deg, #f7f5f1 0%, var(--bg) 100%);
        display: grid;
        place-items: center;
        padding: 24px;
      }}
      .card {{
        width: min(100%, 440px);
        background: var(--card);
        border: 1px solid var(--line);
        border-radius: 18px;
        padding: 28px 28px 22px;
        box-shadow: 0 18px 50px rgba(40, 30, 10, 0.08);
      }}
      .brand {{
        margin: 0 0 8px;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        font-size: 12px;
        font-weight: 700;
        color: var(--accent);
      }}
      h1 {{ margin: 0 0 10px; font-size: 26px; line-height: 1.2; }}
      .lead {{ margin: 0 0 18px; color: var(--muted); }}
      .stack label {{ display: block; margin: 0 0 14px; font-size: 14px; color: var(--muted); }}
      input[type=text], input[type=password], input:not([type]), input[type=email] {{
        display: block;
        width: 100%;
        margin-top: 6px;
        padding: 12px 14px;
        border: 1px solid var(--line);
        border-radius: 10px;
        font: inherit;
        color: var(--ink);
        background: #fff;
      }}
      .choices {{ display: grid; gap: 10px; margin-bottom: 18px; }}
      .choice {{
        display: flex;
        gap: 12px;
        align-items: flex-start;
        margin: 0;
        padding: 12px 14px;
        border: 1px solid var(--line);
        border-radius: 12px;
        color: var(--ink);
        cursor: pointer;
      }}
      .choice input {{ margin-top: 4px; }}
      .choice span {{ display: grid; gap: 2px; }}
      .choice small {{ color: var(--muted); }}
      .actions {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 8px; }}
      .actions.secondary {{ margin-top: 14px; }}
      .btn {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-height: 42px;
        padding: 0 16px;
        border-radius: 10px;
        border: 1px solid transparent;
        font: inherit;
        font-weight: 600;
        text-decoration: none;
        cursor: pointer;
      }}
      .btn.primary {{ background: var(--accent); color: var(--accent-ink); }}
      .btn.ghost {{ background: transparent; border-color: var(--line); color: var(--muted); width: 100%; }}
      .empty {{
        padding: 16px;
        border-radius: 12px;
        background: #f8f6f2;
        border: 1px solid var(--line);
        color: var(--muted);
        display: grid;
        gap: 12px;
      }}
      .empty .btn {{ width: fit-content; }}
      .error {{
        margin: 0 0 14px;
        padding: 10px 12px;
        border-radius: 10px;
        background: #f8e8e8;
        color: var(--danger);
      }}
    </style></head><body><main class="card">{body}</main></body></html>'''
    return HttpResponse(html)


@csrf_exempt
def token(request):
    if request.method == 'OPTIONS':
        return _json({})
    if request.method != 'POST':
        return _json({'error': 'invalid_request'}, 405)
    if request.content_type and 'application/json' in request.content_type:
        try:
            data = json.loads(request.body.decode('utf-8') or '{}')
        except json.JSONDecodeError:
            return _json({'error': 'invalid_request'}, 400)
    else:
        data = request.POST
    grant = data.get('grant_type')
    if grant == 'authorization_code':
        return _exchange_code(data)
    if grant == 'refresh_token':
        return _exchange_refresh(data)
    return _json({'error': 'unsupported_grant_type'}, 400)


def _exchange_code(data):
    raw_code = data.get('code') or ''
    code = MCPOAuthCode.objects.select_related('connection').filter(code_hash=hash_token(raw_code)).first() if raw_code else None
    now = timezone.now()
    if code is None or code.used_at or code.expires_at <= now:
        return _json({'error': 'invalid_grant'}, 400)
    if code.client_id != (data.get('client_id') or '') or code.redirect_uri != (data.get('redirect_uri') or ''):
        return _json({'error': 'invalid_grant'}, 400)
    if not _pkce_ok(data.get('code_verifier') or '', code.code_challenge):
        return _json({'error': 'invalid_grant'}, 400)
    code.used_at = now
    code.save(update_fields=['used_at'])
    return _issue_pair(code.connection, code.client_id, code.scope or 'mcp')


def _exchange_refresh(data):
    row = lookup_token(data.get('refresh_token') or '')
    now = timezone.now()
    if row is None or row.kind != MCPAccessToken.KIND_REFRESH:
        return _json({'error': 'invalid_grant'}, 400)
    if row.expires_at is not None and row.expires_at <= now:
        return _json({'error': 'invalid_grant'}, 400)
    if data.get('client_id') and data.get('client_id') != row.client_id:
        return _json({'error': 'invalid_grant'}, 400)
    row.revoked_at = now
    row.save(update_fields=['revoked_at'])
    return _issue_pair(row.connection, row.client_id, 'mcp')


def _issue_pair(connection, client_id, scope):
    now = timezone.now()
    access = issue_token(
        connection, rotate=False, kind=MCPAccessToken.KIND_ACCESS,
        expires_at=now + ACCESS_TTL, client_id=client_id,
    )
    refresh = issue_token(
        connection, rotate=False, kind=MCPAccessToken.KIND_REFRESH,
        expires_at=now + REFRESH_TTL, client_id=client_id,
    )
    return _json({
        'access_token': access,
        'token_type': 'Bearer',
        'expires_in': int(ACCESS_TTL.total_seconds()),
        'refresh_token': refresh,
        'scope': scope or 'mcp',
    })
