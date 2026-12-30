import os
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import quote

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

import inspect

from crm.delivery import process_delivery, retry_delivery
from crm.intake import validate_ticket_contact
from crm.models import CrmDelivery, STATE_DONE, STATE_ERROR, STATE_PARTIAL
from orders.models import Order
from products.models import Product
from tickets.models import TicketAll
from tickets.phone_fields import clean_text, normalize_phone
import orders.views as order_views


class FakeBitrix:
    def __init__(self):
        self.contacts = []
        self.leads = []
        self.calls = []
        self.fail_next_add = False
        self.unclear_add = False

    def call(self, method, payload=None):
        payload = payload or {}
        self.calls.append((method, payload))
        if method == 'crm.contact.list':
            filt = payload.get('filter') or {}
            rows = []
            for contact in self.contacts:
                if 'PHONE' in filt and filt['PHONE'] in contact.get('phones', []):
                    rows.append({'ID': contact['ID']})
                if 'EMAIL' in filt and filt['EMAIL'] in contact.get('emails', []):
                    rows.append({'ID': contact['ID']})
            return {'result': rows}
        if method == 'crm.contact.add':
            contact_id = 1000 + len(self.contacts) + 1
            fields = payload.get('fields') or {}
            phones = [item['VALUE'] for item in fields.get('PHONE') or []]
            emails = [item['VALUE'] for item in fields.get('EMAIL') or []]
            self.contacts.append({'ID': contact_id, 'phones': phones, 'emails': emails})
            return {'result': contact_id}
        if method == 'crm.lead.list':
            filt = payload.get('filter') or {}
            rows = [
                lead for lead in self.leads
                if lead.get('ORIGIN_ID') == filt.get('ORIGIN_ID')
                and lead.get('ORIGINATOR_ID') == filt.get('ORIGINATOR_ID')
            ]
            return {'result': rows}
        if method == 'crm.lead.add':
            if self.unclear_add:
                self.unclear_add = False
                from crm.exceptions import BitrixError
                raise BitrixError('BITRIX_TIMEOUT', retryable=True, unclear=True)
            if self.fail_next_add:
                self.fail_next_add = False
                from crm.exceptions import BitrixError
                raise BitrixError('BITRIX_UNAVAILABLE', retryable=True)
            lead_id = 8000 + len(self.leads) + 1
            fields = dict(payload.get('fields') or {})
            fields['ID'] = lead_id
            self.leads.append(fields)
            return {'result': lead_id}
        if method == 'crm.lead.get':
            lead_id = int(payload.get('id'))
            for lead in self.leads:
                if int(lead['ID']) == lead_id:
                    return {'result': lead}
            return {'result': {}}
        if method == 'crm.lead.update':
            lead_id = int(payload.get('id'))
            for lead in self.leads:
                if int(lead['ID']) == lead_id:
                    lead.update(payload.get('fields') or {})
            return {'result': True}
        if method == 'crm.lead.productrows.set':
            return {'result': True}
        return {'result': True}


@override_settings(ROOT_URLCONF='settings.urls')
class TicketIntakeTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.fake = FakeBitrix()
        self.patcher = patch('crm.delivery.BitrixClient', return_value=self.fake)
        self.contact_patcher = patch('crm.contacts.BitrixClient', return_value=self.fake)
        self.payload_patcher = patch('crm.payloads.BitrixClient', return_value=self.fake)
        self.patcher.start()
        self.contact_patcher.start()
        self.payload_patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.contact_patcher.stop()
        self.payload_patcher.stop()

    def test_phone_helpers(self):
        self.assertEqual(clean_text('undefined'), '')
        self.assertEqual(normalize_phone('+7 (906) 059-01-10'), '79060590110')

    def test_rejects_missing_contact(self):
        response = self.client.post('/api/tickets/tickets_all/', {'ticket_name': 'Тест'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('телефон или email', response.data['error'])

    def test_rejects_unknown_channel(self):
        contact, error = validate_ticket_contact('79001112233', '', 'голубь')
        self.assertIsNone(contact)
        self.assertIn('способ связи', error)

    def test_accepts_email_channel_without_phone(self):
        response = self.client.post('/api/tickets/tickets_all/', {
            'email': 'client@example.test',
            'communication_method': 'email',
            'ticket_name': 'прайс-лист',
            'text': 'Нужен прайс',
            'page': 'https://gk-polus.ru/pricelist',
            'request_key': 'price-1',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(TicketAll.objects.count(), 1)
        delivery = CrmDelivery.objects.get()
        self.assertEqual(delivery.origin_id, f'tickets_all:{TicketAll.objects.get().id}')

    def test_request_key_does_not_duplicate(self):
        payload = {
            'phone': '79001112233',
            'ticket_name': 'Заказать звонок',
            'user_name': 'Иван',
            'communication_method': 'Телефон',
            'request_key': 'same-click',
        }
        first = self.client.post('/api/tickets/tickets_all/', payload, format='json')
        second = self.client.post('/api/tickets/tickets_all/', payload, format='json')
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(TicketAll.objects.count(), 1)
        self.assertEqual(CrmDelivery.objects.count(), 1)
        self.assertEqual(first.data['id'], second.data['id'])

    def test_creates_one_lead_and_contact(self):
        response = self.client.post('/api/tickets/tickets_all/', {
            'phone': '79001112233',
            'ticket_name': 'Заказать звонок',
            'user_name': 'Иван',
            'communication_method': 'Телефон',
            'request_key': 'lead-1',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        delivery = CrmDelivery.objects.get()
        process_delivery(delivery.id, immediate=True)
        delivery.refresh_from_db()
        self.assertEqual(delivery.state, STATE_DONE)
        self.assertTrue(delivery.lead_id)
        self.assertEqual(len(self.fake.leads), 1)
        self.assertEqual(self.fake.leads[0]['ORIGIN_ID'], delivery.origin_id)
        self.assertEqual(self.fake.leads[0]['SOURCE_ID'], 'WEB')

    def test_recovers_lead_after_unclear_create(self):
        ticket = TicketAll.objects.create(phone='79001112233', ticket_name='Звонок')
        delivery = CrmDelivery.objects.create(
            origin_id=f'tickets_all:{ticket.id}',
            route='tickets_all',
            source_kind='tickets_all',
            source_id=ticket.id,
        )
        self.fake.unclear_add = True
        process_delivery(delivery.id, immediate=True)
        delivery.refresh_from_db()
        self.assertIn(delivery.state, (STATE_ERROR, 'pending', STATE_PARTIAL))

        self.fake.leads.append({
            'ID': 8102,
            'ORIGINATOR_ID': 'POLUS_SITE',
            'ORIGIN_ID': delivery.origin_id,
            'CONTACT_ID': None,
        })
        delivery.next_retry_at = timezone.now() - timedelta(minutes=1)
        delivery.state = 'pending'
        delivery.save()
        process_delivery(delivery.id, immediate=True)
        delivery.refresh_from_db()
        self.assertEqual(delivery.lead_id, 8102)
        self.assertEqual(len([lead for lead in self.fake.leads if lead.get('ORIGIN_ID') == delivery.origin_id]), 1)

    def test_contact_conflict_stops_delivery(self):
        self.fake.contacts = [
            {'ID': 11, 'phones': ['79001112233'], 'emails': []},
            {'ID': 12, 'phones': [], 'emails': ['a@example.test']},
        ]
        ticket = TicketAll.objects.create(
            phone='79001112233',
            email='a@example.test',
            ticket_name='Звонок',
        )
        delivery = CrmDelivery.objects.create(
            origin_id=f'tickets_all:{ticket.id}',
            route='tickets_all',
            source_kind='tickets_all',
            source_id=ticket.id,
        )
        process_delivery(delivery.id, immediate=True)
        delivery.refresh_from_db()
        self.assertEqual(delivery.state, STATE_ERROR)
        self.assertEqual(delivery.error_code, 'CONTACT_CONFLICT')
        self.assertEqual(self.fake.leads, [])

        retry_delivery(delivery, selected_contact_id=11)
        delivery.refresh_from_db()
        self.assertEqual(delivery.contact_id, 11)
        self.assertEqual(delivery.state, STATE_DONE)

    def test_search_items_creates_delivery(self):
        response = self.client.post('/api/tickets/search_items/', {
            'phone': '79001112233',
            'page': 'https://gk-polus.ru/about',
            'request_key': 'about-1',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(CrmDelivery.objects.filter(route='search_items').exists())


class JournalTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        os.environ['CRM_JOURNAL_TOKEN'] = 'journal-secret'
        now = timezone.now()
        CrmDelivery.objects.create(
            origin_id='tickets_all:427',
            route='tickets_all',
            source_kind='tickets_all',
            source_id=427,
            state=STATE_PARTIAL,
            lead_id=8102,
            attempts=1,
            error_code='FILE_PENDING',
            accepted_at=now,
            updated_at=now,
        )

    def test_journal_requires_token(self):
        response = self.client.get('/api/crm/delivery-journal/')
        self.assertEqual(response.status_code, 403)

    def test_journal_hides_personal_data(self):
        response = self.client.get(
            '/api/crm/delivery-journal/',
            HTTP_X_CRM_JOURNAL_TOKEN='journal-secret',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['schema_version'], 1)
        self.assertEqual(response.data['page'], 1)
        item = response.data['items'][0]
        self.assertEqual(item['origin_id'], 'tickets_all:427')
        self.assertEqual(item['lead_id'], 8102)
        self.assertIsNone(item['delivered_at'])
        blob = str(response.data)
        self.assertNotIn('phone', blob)
        self.assertNotIn('email', blob)
        self.assertNotIn('@', blob)

    def test_journal_filters_origin(self):
        response = self.client.get(
            '/api/crm/delivery-journal/?origin_id=tickets_all:427',
            HTTP_X_CRM_JOURNAL_TOKEN='journal-secret',
        )
        self.assertEqual(response.data['total'], 1)
        empty = self.client.get(
            '/api/crm/delivery-journal/?origin_id=tickets_all:1',
            HTTP_X_CRM_JOURNAL_TOKEN='journal-secret',
        )
        self.assertEqual(empty.data['total'], 0)
        self.assertEqual(empty.data['items'], [])
        self.assertTrue(empty.data['complete'])

    def test_journal_is_get_only(self):
        response = self.client.post(
            '/api/crm/delivery-journal/',
            HTTP_X_CRM_JOURNAL_TOKEN='journal-secret',
        )
        self.assertEqual(response.status_code, 405)

    def test_journal_filters_accepted_window(self):
        old = timezone.now() - timedelta(days=2)
        CrmDelivery.objects.filter(origin_id='tickets_all:427').update(
            accepted_at=old,
            updated_at=old,
        )
        start = quote((timezone.now() - timedelta(days=1)).isoformat())
        response = self.client.get(
            f'/api/crm/delivery-journal/?accepted_from={start}',
            HTTP_X_CRM_JOURNAL_TOKEN='journal-secret',
        )
        self.assertEqual(response.data['total'], 0)


@override_settings(ROOT_URLCONF='settings.urls')
class OrderDeliveryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.fake = FakeBitrix()
        self.patcher = patch('crm.delivery.BitrixClient', return_value=self.fake)
        self.contact_patcher = patch('crm.contacts.BitrixClient', return_value=self.fake)
        self.payload_patcher = patch('crm.payloads.BitrixClient', return_value=self.fake)
        self.patcher.start()
        self.contact_patcher.start()
        self.payload_patcher.start()
        self.product = Product.objects.create(
            name='Тестовый товар',
            article='crm-order-1',
            slug='crm-order-1',
            price=1250,
        )

    def tearDown(self):
        self.patcher.stop()
        self.contact_patcher.stop()
        self.payload_patcher.stop()

    def test_order_has_single_delivery_path(self):
        source = inspect.getsource(order_views)
        self.assertNotIn('crm.lead.add', source)
        self.assertIn('enqueue_delivery', source)

        payload = {
            'user_email': 'order-client@example.test',
            'user_name': 'Иванов Иван',
            'user_phone': '79001110099',
            'summa': '1250.00',
            'order_comment': 'Тест',
            'delivery_city': 'Москва',
            'delivery_address': 'Тестовая улица, 1',
            'delivery_method': 'самовывоз',
            'payment_method': 'при получении',
            'payment_method_text': 'при получении',
            'items': [{
                'product_id': self.product.id,
                'quantity': 1,
                'total': 1250,
                'name': 'Тестовый товар',
            }],
            'request_key': 'order-click-1',
        }
        first = self.client.post('/api/payments/', payload, format='json')
        second = self.client.post('/api/payments/', payload, format='json')
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(CrmDelivery.objects.filter(route='order').count(), 1)

        delivery = CrmDelivery.objects.get(route='order')
        self.assertEqual(delivery.origin_id, f'order:{Order.objects.get().id}')
        process_delivery(delivery.id, immediate=True)
        delivery.refresh_from_db()
        self.assertEqual(delivery.state, STATE_DONE)
        self.assertEqual(len(self.fake.leads), 1)
        self.assertEqual(self.fake.leads[0]['ORIGIN_ID'], delivery.origin_id)
        self.assertEqual(self.fake.leads[0]['SOURCE_ID'], 'WEB')
        self.assertTrue(any(method == 'crm.lead.productrows.set' for method, _ in self.fake.calls))
