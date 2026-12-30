import io
import json
import shutil
import tempfile
import zipfile
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from crm.models import CrmDelivery, STATE_DONE
from crm.payloads import COMMENT_LIMIT, FILE_FIELD
from crm.tests import FakeBitrix
from tickets.models import TicketAll

from tickets.phone_fields import clean_text, normalize_phone


class PhoneFieldTests(SimpleTestCase):
    def test_sentinels_are_empty(self):
        self.assertEqual(clean_text("undefined"), "")
        self.assertEqual(clean_text(" NaN "), "")
        self.assertEqual(clean_text(None), "")

    def test_letters_are_rejected(self):
        self.assertIsNone(normalize_phone("тест"))
        self.assertIsNone(normalize_phone("undefined"))
        self.assertIsNone(normalize_phone("12345"))

    def test_russian_numbers_are_normalized(self):
        self.assertEqual(normalize_phone("+7 (906) 059-01-10"), "79060590110")
        self.assertEqual(normalize_phone("89060590110"), "79060590110")
        self.assertEqual(normalize_phone("9060590110"), "79060590110")

URL = '/api/tickets/tickets_all/calculator/'
PDF = b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n'


def item(**extra):
    return {'group': 'Отделка', 'name': 'ОСБ 12 мм', 'qty': 12, 'unit': 'лист.', 'pack': 0,
            'factor': 3.125, 'measure': 'м²', **extra}


def payload(**extra):
    return {
        'id': '6f1c2a4e-0000-4000-8000-000000000001',
        'name': 'Иван', 'phone': '+79060590110', 'comment': 'Нужна доставка', 'consent': True,
        'version': 'v63', 'kind': 'quote', 'page': 'https://gk-polus.ru/kalkulyatory/bytovka/?utm_source=test',
        'calculation': [['Калькулятор', 'Бытовка'], ['Объект или расчёт', '6 × 2,4 м']],
        'materials': [item(), item(group='Крепёж', name='Саморез', qty=250, unit='шт.', pack=100, factor=0, measure='')],
        **extra,
    }


class CalculatorRequestTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.fake = FakeBitrix()
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, True)
        self.enterContext(override_settings(MEDIA_ROOT=media))
        for module in ('delivery', 'contacts', 'payloads'):
            self.enterContext(patch(f'crm.{module}.BitrixClient', return_value=self.fake))

    def send(self, body, project=None):
        with self.captureOnCommitCallbacks(execute=True):
            if project:
                return self.client.post(URL, {'payload': json.dumps(body), 'project': project}, format='multipart')
            return self.client.post(URL, body, format='json')

    def test_saves_calculation_and_delivers_lead(self):
        response = self.send(payload())
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data['accepted'])
        self.assertEqual(response.data['id'], payload()['id'])
        ticket = TicketAll.objects.get()
        self.assertEqual(ticket.ticket_name, 'Калькулятор: Бытовка — запрос КП')
        self.assertEqual((ticket.user_name, ticket.phone), ('Иван', '79060590110'))
        for part in ('Нужна доставка', 'Объект или расчёт: 6 × 2,4 м', '12 лист. · 37,5 м²', '3 уп. по 100 шт.'):
            self.assertIn(part, ticket.text)
        self.assertEqual(CrmDelivery.objects.get().state, STATE_DONE)
        lead = self.fake.leads[0]
        self.assertIn(ticket.text, lead['COMMENTS'])
        self.assertEqual(lead['UTM_SOURCE'], 'test')

    def test_repeat_does_not_duplicate(self):
        self.send(payload())
        response = self.send(payload())
        self.assertTrue(response.data['delivered'])
        self.assertEqual(TicketAll.objects.count(), 1)
        self.assertEqual(len(self.fake.leads), 1)

    def test_help_request(self):
        body = payload()
        del body['kind'], body['materials']
        self.assertEqual(self.send(body).status_code, 201)
        self.assertEqual(TicketAll.objects.get().ticket_name, 'Калькулятор: Бытовка — подбор крепежа')

    def test_bundle_with_project(self):
        source = {'id': 'a', 'label': 'Офис', 'calculator': 'Противопожарные двери', 'summary': 'EI 60',
                  'params': [['Этаж', '2']], 'lines': [{'position': 1, 'item': item()}]}
        body = payload(calculation=[['Калькулятор', 'Список закупки']], sources=[source])
        response = self.send(body, SimpleUploadedFile('plan.pdf', PDF))
        self.assertEqual(response.status_code, 201)
        ticket = TicketAll.objects.get()
        self.assertIn('РАСЧЁТ 1: Офис', ticket.text)
        self.assertIn('Этаж: 2', ticket.text)
        self.assertEqual(ticket.files.count(), 1)
        self.assertEqual(len(self.fake.leads[0][FILE_FIELD]), 1)

    def test_project_only_xlsx(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as archive:
            archive.writestr('xl/workbook.xml', '<workbook/>')
        body = payload(kind='project', materials=None)
        self.assertEqual(self.send(body, SimpleUploadedFile('doors.xlsx', buf.getvalue())).status_code, 201)

    def test_long_calculation_goes_to_attachment(self):
        sources = [{'id': str(i), 'label': f'Расчёт {i}', 'calculator': 'Бытовка', 'summary': 'Дом',
                    'params': [['Параметр', 'значение ' * 40]] * 10, 'lines': [{'position': 1, 'item': item()}]}
                   for i in range(10)]
        self.assertEqual(self.send(payload(sources=sources)).status_code, 201)
        ticket = TicketAll.objects.get()
        self.assertGreater(len(ticket.text), COMMENT_LIMIT)
        self.assertEqual(ticket.files.count(), 1)
        comments = self.fake.leads[0]['COMMENTS']
        self.assertLess(len(comments), COMMENT_LIMIT + 200)
        self.assertIn('Полный расчёт во вложении', comments)

    def test_invalid_requests(self):
        for extra in ({'consent': False}, {'name': '123'}, {'phone': '123'}, {'id': ''}, {'kind': 'x'},
                      {'calculation': []}, {'materials': []}, {'materials': [item(qty=-1)]},
                      {'materials': [item(unit=['шт.'])]}, {'materials': [item()] * 151},
                      {'sources': [{'label': 'a', 'calculator': 'b', 'summary': 'c', 'lines': [{'position': 9, 'item': item()}]}]}):
            self.assertEqual(self.send(payload(**extra)).status_code, 400, extra)
        self.assertEqual(self.client.post(URL, [1], format='json').status_code, 400)
        self.assertEqual(self.client.post(URL, {'a': 'b'}, format='multipart').status_code, 400)
        response = self.send(payload(), SimpleUploadedFile('plan.pdf', b'not a pdf at all'))
        self.assertEqual(response.data['error'], 'project')
        self.assertEqual(self.send(payload(kind='project', materials=None)).data['error'], 'project')
        self.assertFalse(TicketAll.objects.exists())
