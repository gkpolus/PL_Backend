import asyncio
import base64
import hashlib
import json
from urllib.parse import parse_qs, urlparse

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from mcp_gateway.context import CallContext, current_call
from mcp_gateway.exceptions import MCPDenied, MCPError
from mcp_gateway.models import MCPAccessToken, MCPConnection, MCPFieldRule, MCPGrant, MCPRole
from mcp_gateway.policy import allowed_actions, field_allowed
from faqs.models import FAQItem
from faqs.services import faq_warnings
from mcp_gateway.services.products import (
    create_product,
    export_product_faq,
    get_product,
    list_products,
    update_product,
    update_product_faq_batch,
)
from mcp_gateway.tokens import issue_token, resolve_token, revoke_tokens
from mcp_gateway.tools import _arun
from products.models import Product

User = get_user_model()


def make_user(email, phone, superuser=False):
    return User.objects.create_user(
        email=email,
        phone=phone,
        password='test-pass-123',
        is_active=True,
        is_superuser=superuser,
        is_staff=superuser,
    )


class PolicyTests(TestCase):
    def setUp(self):
        self.user = make_user('mcp-policy@example.com', '+70000000001')
        self.role = MCPRole.objects.create(name='Контент тест')
        MCPGrant.objects.create(role=self.role, entity='products', action='read')
        MCPGrant.objects.create(role=self.role, entity='products', action='update')
        MCPGrant.objects.create(role=self.role, entity='products', action='create')
        for field in ('name', 'description', 'seo_title'):
            MCPFieldRule.objects.create(
                role=self.role, entity='products', field=field, action='update', effect='allow',
            )
            MCPFieldRule.objects.create(
                role=self.role, entity='products', field=field, action='create', effect='allow',
            )
        self.connection = MCPConnection.objects.create(name='Контент', user=self.user, role=self.role)

    def test_price_and_article_stay_closed(self):
        self.assertTrue(field_allowed(self.connection, 'products', 'update', 'name'))
        self.assertFalse(field_allowed(self.connection, 'products', 'update', 'price'))
        self.assertFalse(field_allowed(self.connection, 'products', 'update', 'article'))
        self.assertFalse(field_allowed(self.connection, 'products', 'update', 'product_count'))

    def test_connection_rules_cannot_expand_role(self):
        MCPGrant.objects.create(connection=self.connection, entity='products', action='delete')
        MCPGrant.objects.create(connection=self.connection, entity='products', action='update')
        MCPFieldRule.objects.create(
            connection=self.connection, entity='products', field='price', action='update', effect='allow',
        )
        MCPFieldRule.objects.create(
            connection=self.connection, entity='products', field='name', action='update', effect='allow',
        )
        if hasattr(self.connection, '_mcp_policy'):
            del self.connection._mcp_policy
        self.assertNotIn('delete', allowed_actions(self.connection, 'products'))
        self.assertFalse(field_allowed(self.connection, 'products', 'update', 'price'))
        self.assertTrue(field_allowed(self.connection, 'products', 'update', 'name'))

    def test_deny_wins(self):
        MCPFieldRule.objects.create(
            connection=self.connection, entity='products', field='name', action='update', effect='deny',
        )
        if hasattr(self.connection, '_mcp_policy'):
            del self.connection._mcp_policy
        self.assertFalse(field_allowed(self.connection, 'products', 'update', 'name'))

    def test_create_allows_article_once(self):
        self.assertTrue(field_allowed(self.connection, 'products', 'create', 'article'))
        self.assertFalse(field_allowed(self.connection, 'products', 'update', 'article'))


class TokenAndProductTests(TestCase):
    def setUp(self):
        self.user = make_user('mcp-token@example.com', '+70000000002')
        self.role = MCPRole.objects.create(name='Запись контента')
        MCPGrant.objects.create(role=self.role, entity='products', action='read')
        MCPGrant.objects.create(role=self.role, entity='products', action='update')
        MCPGrant.objects.create(role=self.role, entity='products', action='create')
        for field in ('name', 'description', 'content', 'seo_title'):
            MCPFieldRule.objects.create(
                role=self.role, entity='products', field=field, action='update', effect='allow',
            )
            MCPFieldRule.objects.create(
                role=self.role, entity='products', field=field, action='create', effect='allow',
            )
        self.connection = MCPConnection.objects.create(name='AI', user=self.user, role=self.role)
        self.product = Product.objects.create(
            name='Старое имя',
            article='SKU-1',
            slug='staroe-imya',
            price=100,
            product_count=4,
        )

    def test_token_roundtrip_and_revoke(self):
        raw = issue_token(self.connection)
        self.assertTrue(raw.startswith('mcp_'))
        resolved = resolve_token(raw)
        self.assertEqual(resolved.connection_id, self.connection.id)
        self.assertNotIn(raw, resolved.token_hash)
        revoke_tokens(self.connection)
        self.assertIsNone(resolve_token(raw))

    def test_update_name_keeps_price(self):
        result = update_product(self.connection, self.product.id, {'name': 'Новое имя', 'seo_title': 'SEO'})
        self.assertTrue(result['ok'])
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, 'Новое имя')
        self.assertEqual(self.product.price, 100)
        self.assertEqual(self.product.article, 'SKU-1')

    def test_update_price_is_rejected(self):
        with self.assertRaises(MCPDenied):
            update_product(self.connection, self.product.id, {'name': 'Имя', 'price': 5})
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, 'Старое имя')
        self.assertEqual(self.product.price, 100)

    def test_create_sets_article_without_opening_price(self):
        created = create_product(self.connection, {
            'name': 'Новый',
            'article': 'SKU-NEW',
            'description': 'Текст',
        })
        self.assertTrue(created['ok'])
        product = Product.objects.get(article='SKU-NEW')
        self.assertEqual(product.price, 0)
        self.assertEqual(created['item']['price'], 0)
        self.assertEqual(created['item']['article'], 'SKU-NEW')


class AdminApiSeparationTests(TestCase):
    def setUp(self):
        self.superuser = make_user('mcp-admin@example.com', '+70000000003', superuser=True)
        self.other = make_user('mcp-user@example.com', '+70000000004')
        self.client = APIClient()

    def test_superuser_can_open_overview_and_plain_user_cannot(self):
        token = str(RefreshToken.for_user(self.superuser).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = self.client.get('/api/mcp/overview/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['gateway']['path'], '/mcp')

        user_token = str(RefreshToken.for_user(self.other).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {user_token}')
        denied = self.client.get('/api/mcp/overview/')
        self.assertEqual(denied.status_code, 403)

    def test_mcp_connection_token_is_not_an_admin_jwt(self):
        role = MCPRole.objects.create(name='Пустая')
        connection = MCPConnection.objects.create(name='Чужой', user=self.other, role=role)
        raw = issue_token(connection)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {raw}')
        response = self.client.get('/api/mcp/overview/')
        self.assertIn(response.status_code, (401, 403))


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'mcp-tests'}})
class RateLimitTests(TestCase):
    def test_rate_limit(self):
        from mcp_gateway.rate import allow_request
        user = make_user('mcp-rate@example.com', '+70000000005')
        connection = MCPConnection.objects.create(
            name='Лимит', user=user, rate_limit_per_minute=2,
        )
        self.assertTrue(allow_request(connection))
        self.assertTrue(allow_request(connection))
        self.assertFalse(allow_request(connection))


class CharacteristicsTests(TestCase):
    def setUp(self):
        self.user = make_user('mcp-char@example.com', '+70000000008')
        self.role = MCPRole.objects.create(name='Характеристики')
        MCPGrant.objects.create(role=self.role, entity='products', action='read')
        MCPGrant.objects.create(role=self.role, entity='products', action='update')
        MCPGrant.objects.create(role=self.role, entity='characteristics', action='read')
        MCPGrant.objects.create(role=self.role, entity='characteristics', action='create')
        MCPGrant.objects.create(role=self.role, entity='characteristics', action='update')
        for field in ('name', 'param_type', 'parameter_ids'):
            MCPFieldRule.objects.create(
                role=self.role, entity='characteristics', field=field, action='create', effect='allow',
            )
            MCPFieldRule.objects.create(
                role=self.role, entity='characteristics', field=field, action='update', effect='allow',
            )
        MCPFieldRule.objects.create(
            role=self.role, entity='products', field='characteristics', action='update', effect='allow',
        )
        self.connection = MCPConnection.objects.create(name='Char', user=self.user, role=self.role)
        self.product = Product.objects.create(
            name='Товар с хар-ками',
            article='SKU-CHAR-1',
            slug='tovar-char',
            price=10,
            product_count=1,
        )

    def test_create_kind_unit_and_set_on_product(self):
        from mcp_gateway.services.characteristics import (
            create_kind,
            create_unit,
            list_product_characteristics,
            set_product_characteristic,
        )
        kind = create_kind(self.connection, {'name': 'Площадь', 'param_type': 'text'})
        self.assertTrue(kind['ok'])
        unit = create_unit(self.connection, {'name': 'м2', 'parameter_ids': [kind['item']['id']]})
        self.assertTrue(unit['ok'])
        saved = set_product_characteristic(
            self.connection,
            self.product.id,
            '12.5',
            characteristic_id=kind['item']['id'],
            unit_id=unit['item']['id'],
            position=1,
        )
        self.assertTrue(saved['ok'])
        self.assertEqual(saved['item']['value'], '12.5')
        self.assertEqual(saved['item']['unit_name'], 'м2')
        listed = list_product_characteristics(self.connection, self.product.id)
        self.assertEqual(listed['items'][0]['characteristic_name'], 'Площадь')

    def test_create_missing_kind_from_product_set(self):
        from mcp_gateway.services.characteristics import set_product_characteristic
        saved = set_product_characteristic(
            self.connection,
            self.product.id,
            '10',
            characteristic_name='Вес',
            unit_name='кг',
            create_missing=True,
        )
        self.assertTrue(saved['ok'])
        self.assertEqual(saved['item']['characteristic_name'], 'Вес')
        self.assertEqual(saved['item']['unit_name'], 'кг')


class AsyncToolBridgeTests(TransactionTestCase):
    def test_products_search_works_from_async_context(self):
        user = make_user('mcp-async@example.com', '+70000000007')
        role = MCPRole.objects.create(name='Async read')
        MCPGrant.objects.create(role=role, entity='products', action='read')
        connection = MCPConnection.objects.create(name='Async', user=user, role=role)
        Product.objects.create(name='Дофамин', article='ДФ001000004170', slug='dofamin', price=10, product_count=1)

        async def call_tool():
            token = current_call.set(CallContext(connection, 'chatgpt-test'))
            try:
                return await _arun(
                    'products_search',
                    lambda conn, label: list_products(
                        conn, query='ДФ001000004170', page=1, page_size=20,
                        client_label=label, tool_name='products_search',
                    ),
                )
            finally:
                current_call.reset(token)

        result = asyncio.run(call_tool())
        self.assertTrue(result['ok'])
        self.assertEqual(result['items'][0]['article'], 'ДФ001000004170')


class ChatGPTOAuthTests(TestCase):
    def setUp(self):
        self.user = make_user('mcp-oauth@example.com', '+70000000006')
        self.role = MCPRole.objects.create(name='OAuth чтение')
        MCPGrant.objects.create(role=self.role, entity='products', action='read')
        self.connection = MCPConnection.objects.create(name='ChatGPT', user=self.user, role=self.role)
        self.http = Client()

    def test_metadata_advertises_registration_and_pkce(self):
        response = self.http.get('/.well-known/oauth-authorization-server')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn('/oauth/register', body['registration_endpoint'])
        self.assertEqual(body['code_challenge_methods_supported'], ['S256'])
        self.assertTrue(body['client_id_metadata_document_supported'])

    def test_registration_rejects_foreign_redirect(self):
        response = self.http.post(
            '/oauth/register',
            data=json.dumps({'redirect_uris': ['https://evil.example/callback']}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)

    def test_authorization_code_becomes_connection_token(self):
        registered = self.http.post(
            '/oauth/register',
            data=json.dumps({
                'client_name': 'ChatGPT',
                'redirect_uris': ['https://chatgpt.com/connector/oauth/callback'],
            }),
            content_type='application/json',
        )
        self.assertEqual(registered.status_code, 201)
        client_id = registered.json()['client_id']
        verifier = 'chatgpt-pkce-verifier-value-0123456789'
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        start = self.http.get('/oauth/authorize', {
            'response_type': 'code',
            'client_id': client_id,
            'redirect_uri': 'https://chatgpt.com/connector/oauth/callback',
            'code_challenge': challenge,
            'code_challenge_method': 'S256',
            'state': 'st',
        })
        self.assertEqual(start.status_code, 200)
        login = self.http.post('/oauth/authorize', {'action': 'login', 'login': self.user.phone, 'password': 'test-pass-123'})
        self.assertContains(login, 'ChatGPT')
        approved = self.http.post('/oauth/authorize', {'action': 'approve', 'connection_id': self.connection.id})
        self.assertEqual(approved.status_code, 302)
        code = parse_qs(urlparse(approved['Location']).query)['code'][0]
        exchanged = self.http.post('/oauth/token', {
            'grant_type': 'authorization_code',
            'code': code,
            'client_id': client_id,
            'redirect_uri': 'https://chatgpt.com/connector/oauth/callback',
            'code_verifier': verifier,
        })
        self.assertEqual(exchanged.status_code, 200)
        payload = exchanged.json()
        access = resolve_token(payload['access_token'])
        self.assertEqual(access.connection_id, self.connection.id)
        self.assertIsNone(resolve_token(payload['refresh_token']))
        refreshed = self.http.post('/oauth/token', {
            'grant_type': 'refresh_token',
            'refresh_token': payload['refresh_token'],
            'client_id': client_id,
        })
        self.assertEqual(refreshed.status_code, 200)
        self.assertIsNotNone(resolve_token(refreshed.json()['access_token']))

    def test_deny_returns_to_chatgpt(self):
        registered = self.http.post(
            '/oauth/register',
            data=json.dumps({
                'client_name': 'ChatGPT',
                'redirect_uris': ['https://chatgpt.com/connector/oauth/callback'],
            }),
            content_type='application/json',
        )
        client_id = registered.json()['client_id']
        self.http.get('/oauth/authorize', {
            'response_type': 'code',
            'client_id': client_id,
            'redirect_uri': 'https://chatgpt.com/connector/oauth/callback',
            'code_challenge': 'qjSoySDkgh_EMNVJp1dJaRo_D1f2UhjnYnzsI6U5ILM',
            'code_challenge_method': 'S256',
            'state': 'back-please',
        })
        denied = self.http.post('/oauth/authorize', {'action': 'deny'})
        self.assertEqual(denied.status_code, 302)
        location = urlparse(denied['Location'])
        self.assertEqual(location.hostname, 'chatgpt.com')
        query = parse_qs(location.query)
        self.assertEqual(query['error'], ['access_denied'])
        self.assertEqual(query['state'], ['back-please'])

    def test_chatgpt_metadata_url_is_accepted_when_fetch_fails(self):
        client_id = 'https://chatgpt.com/oauth/vy5yMgMWurPR/client.json'
        redirect_uri = 'https://chatgpt.com/connector/oauth/vy5yMgMWurPR'
        with patch('mcp_gateway.oauth.urlopen', side_effect=OSError('network blocked')):
            response = self.http.get('/oauth/authorize', {
                'response_type': 'code',
                'client_id': client_id,
                'redirect_uri': redirect_uri,
                'code_challenge': 'qjSoySDkgh_EMNVJp1dJaRo_D1f2UhjnYnzsI6U5ILM',
                'code_challenge_method': 'S256',
                'state': 'oauth_s_test',
                'resource': 'https://admin.gk-polus.ru/mcp',
            })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Вход для подключения ИИ')
        with patch('mcp_gateway.oauth.urlopen', side_effect=OSError('network blocked')):
            foreign = self.http.get('/oauth/authorize', {
                'response_type': 'code',
                'client_id': client_id,
                'redirect_uri': 'https://evil.example/callback',
                'code_challenge': 'qjSoySDkgh_EMNVJp1dJaRo_D1f2UhjnYnzsI6U5ILM',
                'code_challenge_method': 'S256',
            })
        self.assertEqual(foreign.status_code, 400)

    def test_manual_rotate_keeps_oauth_access_token(self):
        manual = issue_token(self.connection)
        oauth_access = issue_token(self.connection, rotate=False, kind=MCPAccessToken.KIND_ACCESS)
        issue_token(self.connection, rotate=True)
        self.assertIsNone(resolve_token(manual))
        self.assertIsNotNone(resolve_token(oauth_access))


class SheetColumnTests(TestCase):
    def setUp(self):
        from products.models import Brand, Category, DynamicParameter, Manufacturer, Tag

        self.user = make_user('mcp-sheet@example.com', '+70000000007')
        self.role = MCPRole.objects.create(name='Таблица')
        MCPGrant.objects.create(role=self.role, entity='products', action='read')
        MCPGrant.objects.create(role=self.role, entity='products', action='create')
        MCPGrant.objects.create(role=self.role, entity='products', action='update')
        MCPGrant.objects.create(role=self.role, entity='characteristics', action='create')
        for action in ('create', 'update'):
            for field in ('name', 'brand_id', 'manufacturer_id', 'category_ids', 'tag_ids'):
                MCPFieldRule.objects.create(
                    role=self.role, entity='products', field=field, action=action, effect='allow',
                )
        MCPFieldRule.objects.create(
            role=self.role, entity='products', field='characteristics', action='update', effect='allow',
        )
        MCPFieldRule.objects.create(
            role=self.role, entity='characteristics', field='name', action='create', effect='allow',
        )
        self.connection = MCPConnection.objects.create(name='Таблица', user=self.user, role=self.role)
        self.brand = Brand.objects.create(name='Ferroni', slug='ferroni')
        self.manufacturer = Manufacturer.objects.create(name='ООО "Феррони Йошкар-Ола"', slug='ferroni-yoshkar')
        self.category = Category.objects.create(name='Двери и окна', slug='dveri-i-okna')
        self.tag = Tag.objects.create(name='входные')
        DynamicParameter.objects.create(name='Бренд', param_type='text')

    def test_sheet_names_fill_manufacturer_brand_and_characteristic(self):
        created = create_product(self.connection, {
            'name': 'Дверь',
            'article': 'ДФ-1',
            'brand': 'Ferroni',
            'manufacturer': 'ООО «Феррони Йошкар-Ола»',
            'category_slugs': 'Двери и окна',
            'tags': 'входные',
            'characteristics': {'Бренд': 'Ferroni', 'Производитель': 'ООО "Феррони Йошкар-Ола"'},
        })
        self.assertTrue(created['ok'])
        product = Product.objects.get(article='ДФ-1')
        self.assertEqual(product.brand_id, self.brand.id)
        self.assertEqual(product.manufacturer_id, self.manufacturer.id)
        self.assertEqual(list(product.category.values_list('id', flat=True)), [self.category.id])
        self.assertEqual(list(product.tags.values_list('id', flat=True)), [self.tag.id])
        values = {
            row.dynamic_parameter.name: row.value
            for row in product.dynamic_parameter_values.select_related('dynamic_parameter')
        }
        self.assertEqual(values['Бренд'], 'Ferroni')
        self.assertEqual(values['Производитель'], 'ООО "Феррони Йошкар-Ола"')

    def test_unknown_manufacturer_is_reported(self):
        with self.assertRaises(MCPError):
            create_product(self.connection, {
                'name': 'Дверь',
                'article': 'ДФ-2',
                'manufacturer': 'Нет такого завода',
            })

    def test_manufacturer_stays_closed_without_grant(self):
        MCPFieldRule.objects.filter(role=self.role, field='manufacturer_id').delete()
        if hasattr(self.connection, '_mcp_policy'):
            del self.connection._mcp_policy
        with self.assertRaises(MCPDenied):
            create_product(self.connection, {
                'name': 'Дверь',
                'article': 'ДФ-3',
                'manufacturer': 'ООО "Феррони Йошкар-Ола"',
            })


class ProductFaqTests(TestCase):
    def setUp(self):
        self.user = make_user('mcp-faq@example.com', '+70000000008')
        self.role = MCPRole.objects.create(name='FAQ')
        MCPGrant.objects.create(role=self.role, entity='products', action='read')
        MCPGrant.objects.create(role=self.role, entity='products', action='update')
        MCPFieldRule.objects.create(
            role=self.role, entity='products', field='faq', action='update', effect='allow',
        )
        self.connection = MCPConnection.objects.create(name='FAQ', user=self.user, role=self.role)
        self.product = Product.objects.create(
            name='Дверь мет. 7,5 см Гарда Серебро Белый Ясень Внутреннее открывание 860 правая',
            article='ДФ001000005192',
            slug='garda-860',
            price=100,
            product_count=1,
        )
        self.other = Product.objects.create(
            name='Другая дверь 960 левая',
            article='ДФ-OTHER',
            slug='other-door',
            price=100,
            product_count=1,
        )

    def test_faq_stays_closed_without_grant(self):
        MCPFieldRule.objects.filter(role=self.role, field='faq').delete()
        if hasattr(self.connection, '_mcp_policy'):
            del self.connection._mcp_policy
        with self.assertRaises(MCPDenied):
            update_product(self.connection, self.product.id, {
                'faq': [{'question': 'Ширина?', 'answer': '860 мм'}],
            })

    def test_get_returns_faq_and_repeat_does_not_duplicate(self):
        pairs = [
            {'question': 'Какой размер двери по коробке?', 'answer': '2050 × 860 мм'},
            {'question': 'Куда открывается эта дверь?', 'answer': 'Правое внутреннее открывание.'},
        ]
        first = update_product_faq_batch(self.connection, [{
            'id': self.product.id,
            'article': self.product.article,
            'faq': pairs + pairs[:1],
        }])
        self.assertTrue(first['ok'])
        self.assertEqual(first['items'][0]['faq_count'], 2)
        self.assertTrue(first['items'][0]['warnings'])
        second = update_product_faq_batch(self.connection, [{
            'id': self.product.id,
            'article': self.product.article,
            'faq': pairs,
        }])
        self.assertTrue(second['ok'])
        self.assertEqual(FAQItem.objects.filter(item=self.product).count(), 2)
        card = get_product(self.connection, self.product.id)
        self.assertEqual(len(card['item']['faq']), 2)
        self.assertEqual(card['item']['article'], 'ДФ001000005192')

    def test_article_mismatch_does_not_write_and_other_item_continues(self):
        result = update_product_faq_batch(self.connection, [
            {
                'id': self.product.id,
                'article': 'WRONG',
                'faq': [{'question': 'Чужой вопрос?', 'answer': 'Нет'}],
            },
            {
                'id': self.other.id,
                'article': self.other.article,
                'faq': [{'question': 'Ширина?', 'answer': '960 мм, левая'}],
            },
        ])
        self.assertEqual(result['status'], 'partial')
        self.assertFalse(result['items'][0]['ok'])
        self.assertIn('Артикул не совпадает', result['items'][0]['error'])
        self.assertTrue(result['items'][1]['ok'])
        self.assertEqual(FAQItem.objects.filter(item=self.product).count(), 0)
        self.assertEqual(FAQItem.objects.filter(item=self.other).count(), 1)

    def test_export_includes_article_and_width_warning(self):
        FAQItem.objects.create(item=self.product, question='Какая ширина?', answer='960 мм')
        exported = export_product_faq(self.connection, articles=[self.product.article])
        self.assertEqual(exported['total'], 1)
        item = exported['items'][0]
        self.assertEqual(item['id'], self.product.id)
        self.assertEqual(item['article'], 'ДФ001000005192')
        self.assertTrue(any('960' in warning for warning in item['warnings']))

    def test_matching_door_faq_has_no_width_warning(self):
        warnings = faq_warnings(self.product, [
            {'question': 'Какой размер двери по коробке?', 'answer': '2050 × 860 мм: сначала указана высота, затем ширина.'},
            {'question': 'Куда открывается эта дверь?', 'answer': 'Дверь правого внутреннего открывания: полотно открывается внутрь помещения.'},
        ])
        self.assertEqual(warnings, [])


class ProductFaqApiTests(TestCase):
    def setUp(self):
        self.user = make_user('faq-admin@example.com', '+70000000009', superuser=True)
        self.client = APIClient()
        token = str(RefreshToken.for_user(self.user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        self.product = Product.objects.create(
            name='Дверь 860 правая',
            article='ДФ-API',
            slug='door-api',
            price=10,
            product_count=1,
        )

    def test_bulk_and_export(self):
        response = self.client.post('/api/products/faq-bulk/', {
            'items': [{
                'id': self.product.id,
                'article': 'ДФ-API',
                'faq': [{'question': 'Ширина?', 'answer': '860 мм'}],
            }],
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['items'][0]['ok'])
        again = self.client.post('/api/products/faq-bulk/', {
            'items': [{
                'id': self.product.id,
                'article': 'ДФ-API',
                'faq': [{'question': 'Ширина?', 'answer': '860 мм'}],
            }],
        }, format='json')
        self.assertEqual(again.status_code, 200)
        self.assertEqual(FAQItem.objects.filter(item=self.product).count(), 1)
        exported = self.client.get('/api/products/faq-export/', {'articles': 'ДФ-API'})
        self.assertEqual(exported.status_code, 200)
        self.assertEqual(exported.data['items'][0]['faq'][0]['answer'], '860 мм')

    def test_anonymous_cannot_export(self):
        self.client.credentials()
        response = self.client.get('/api/products/faq-export/')
        self.assertEqual(response.status_code, 401)
