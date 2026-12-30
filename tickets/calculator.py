"""Проверка и текстовое представление заявки из калькуляторов сайта."""
import json
import math
import os
import re
import zipfile
from decimal import ROUND_HALF_UP, Decimal

from django.core.files.uploadedfile import SimpleUploadedFile

from crm.payloads import CALC_FILE_PREFIX, CALC_TITLE_PREFIX, COMMENT_LIMIT
from tickets.phone_fields import clean_text, normalize_phone

MAX_PAYLOAD = 400_000
MAX_PROJECT_SIZE = 5 * 1024 * 1024
MAX_ITEMS = 150
MAX_SOURCES = 100
MAX_PAIRS = 400

UNITS = {'шт.', 'уп.', 'лист.', 'рул.', 'м', 'пог. м', 'м²', 'м³', 'кг', 'компл.', 'л', 'т', 'пара', 'меш.'}
WHOLE_UNITS = {'шт.', 'уп.', 'лист.', 'рул.', 'компл.', 'пара', 'меш.'}
KINDS = {
    'help': 'подбор крепежа',
    'quote': 'запрос КП',
    'project': 'расчёт по проекту',
}
LIST_NAME = 'Список закупки'

_CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]')
_KEY = re.compile(r'^[A-Za-z0-9-]{8,64}$')


class CalculatorError(Exception):
    def __init__(self, code='invalid'):
        super().__init__(code)
        self.code = code


def _fail(code='invalid'):
    raise CalculatorError(code)


def _str(value, limit, required=True, multiline=False):
    if value is None and not required:
        return ''
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or len(value) > limit:
        _fail()
    value = _CONTROL.sub(' ', value.replace('\r\n', '\n'))
    value = value.strip() if multiline else ' '.join(value.split())
    if required and not value:
        _fail()
    return value


def _num(value, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail()
    if not 0 <= value <= maximum or not math.isfinite(value):
        _fail()
    return value


def _int(value, maximum):
    value = _num(value, maximum)
    if value != int(value):
        _fail()
    return int(value)


def _list(value, limit, required=False):
    if value is None and not required:
        return []
    if not isinstance(value, list) or len(value) > limit or (required and not value):
        _fail()
    return value


def _pairs(value, required=False):
    pairs = []
    for pair in _list(value, MAX_PAIRS, required):
        if not isinstance(pair, list) or len(pair) != 2:
            _fail()
        label = _str(pair[0], 200, required=False)
        text = _str(pair[1], 4000, required=False)
        if label and text:
            pairs.append((label, text))
    if required and not pairs:
        _fail()
    return pairs


def _item(raw):
    if not isinstance(raw, dict):
        _fail()
    unit = raw.get('unit')
    if not isinstance(unit, str) or unit not in UNITS:
        _fail()
    qty = _num(raw.get('qty'), 1e8)
    if qty <= 0 or (unit in WHOLE_UNITS and qty != int(qty)):
        _fail()
    pack = _int(raw.get('pack', 0), 1e6)
    factor = _num(raw.get('factor', 0), 1e6)
    carton = _int(raw.get('carton', 0), 1e6)
    measure = raw.get('measure', '')
    if pack and (unit != 'шт.' or factor):
        _fail()
    if factor and (not isinstance(measure, str) or measure not in UNITS):
        _fail()
    return {
        'group': _str(raw.get('group'), 60),
        'name': _str(raw.get('name'), 180),
        'qty': qty, 'unit': unit, 'pack': pack, 'factor': factor,
        'measure': measure if factor else '', 'carton': carton,
    }


def fmt(value, digits=4):
    number = Decimal(str(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    text = f'{number:,f}'
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return text.replace(',', ' ').replace('.', ',')


def amount(item):
    """Количество к закупке в том же виде, что показывает калькулятор."""
    qty, pack, factor = item['qty'], item['pack'], item['factor']
    if item['carton'] and factor:
        boxes = math.ceil(qty / item['carton'])
        return f"{fmt(qty)} рул. · {fmt(qty * factor)} пог. м · {fmt(boxes)} кор. по {fmt(item['carton'])} рул."
    if pack:
        packs = math.ceil(qty / pack)
        return f'нужно {fmt(qty)} шт. · {fmt(packs)} уп. по {fmt(pack)} шт. · {fmt(packs * pack)} шт.'
    text = f"{fmt(qty)} {item['unit']}"
    if factor:
        precise = item['measure'] == 'м³' or (item['measure'] == 'м²' and item['name'].startswith('Вагонка · '))
        text += f" · {fmt(qty * factor, 9 if precise else 4)} {item['measure']}"
    return text


def _name(value):
    name = _str(value, 80)
    if not name[0].isalpha() or not all(ch.isalpha() or ch in " .’'-" for ch in name):
        _fail()
    return name


def _phone(value):
    raw = _str(value, 30)
    if not re.fullmatch(r'\+?[\d()\s.-]+', raw):
        _fail()
    phone = normalize_phone(raw)
    if not phone:
        _fail()
    return phone


def check_project(upload):
    ext = os.path.splitext(upload.name or '')[1].lower()
    if ext not in ('.pdf', '.xlsx') or not 8 <= upload.size <= MAX_PROJECT_SIZE:
        _fail('project')
    try:
        if ext == '.pdf':
            head = upload.read(5)
            upload.seek(max(0, upload.size - 2048))
            valid = head == b'%PDF-' and b'%%EOF' in upload.read()
        else:
            with zipfile.ZipFile(upload) as archive:
                valid = 'xl/workbook.xml' in archive.namelist()
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
        valid = False
    finally:
        upload.seek(0)
    if not valid:
        _fail('project')


def read_payload(data):
    raw = data.get('payload') if hasattr(data, 'get') else None
    if isinstance(raw, str):
        if len(raw) > MAX_PAYLOAD:
            _fail()
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            _fail()
    elif not isinstance(data, dict) or len(json.dumps(data, ensure_ascii=False)) > MAX_PAYLOAD:
        _fail()
    if not isinstance(data, dict):
        _fail()
    key = data.get('id')
    if not isinstance(key, str) or not _KEY.match(key):
        _fail()
    return data, key


def build_request(data, project=None):
    if data.get('consent') is not True:
        _fail()
    kind = data.get('kind') or 'help'
    if not isinstance(kind, str) or kind not in KINDS:
        _fail()
    name = _name(data.get('name'))
    phone = _phone(data.get('phone'))
    comment = _str(data.get('comment'), 800, required=False, multiline=True)
    page = clean_text(_str(data.get('page'), 2000, required=False)) or '/kalkulyatory/'
    calculation = _pairs(data.get('calculation'), required=True)
    items = [_item(raw) for raw in _list(data.get('materials'), MAX_ITEMS, required=kind == 'quote')]
    if kind != 'quote' and items:
        _fail()
    if kind == 'project' and project is None:
        _fail('project')
    if project is not None:
        check_project(project)

    sources = []
    for raw in _list(data.get('sources'), MAX_SOURCES):
        if not isinstance(raw, dict) or kind != 'quote':
            _fail()
        lines = []
        for line in _list(raw.get('lines'), MAX_ITEMS, required=True):
            if not isinstance(line, dict):
                _fail()
            position = _int(line.get('position'), len(items))
            if not position:
                _fail()
            lines.append((position, _item(line.get('item'))))
        sources.append({
            'label': _str(raw.get('label'), 80),
            'calculator': _str(raw.get('calculator'), 100),
            'summary': _str(raw.get('summary'), 230),
            'params': _pairs(raw.get('params')),
            'lines': lines,
        })

    subject = dict(calculation).get('Калькулятор', '')[:120]
    calculators = {source['calculator'] for source in sources}
    if len(calculators) == 1:
        subject = calculators.pop()
    if subject == LIST_NAME:
        title = f'{CALC_TITLE_PREFIX}{LIST_NAME.lower()} — {KINDS[kind]}'
    elif subject:
        title = f'{CALC_TITLE_PREFIX}{subject} — {KINDS[kind]}'
    else:
        title = f'{CALC_TITLE_PREFIX}{KINDS[kind]}'

    out = []
    if comment:
        out += [f'Комментарий клиента: {comment}', '']
    out.append('ПАРАМЕТРЫ РАСЧЁТА')
    out += [f'{label}: {text}' for label, text in calculation]
    if items:
        out += ['', 'МАТЕРИАЛЫ К ЗАКУПКЕ']
        out += [f"{i}. {item['group']} · {item['name']} — {amount(item)}" for i, item in enumerate(items, 1)]
    for i, source in enumerate(sources, 1):
        out += ['', f"РАСЧЁТ {i}: {source['label']} ({source['calculator']})", source['summary']]
        out += [f'{label}: {text}' for label, text in source['params']]
        out.append('Состав:')
        out += [f"- {item['group']} · {item['name']} — {amount(item)} (поз. {pos})" for pos, item in source['lines']]
    text = '\n'.join(out)

    files = [project] if project is not None else []
    if len(text) > COMMENT_LIMIT:
        files.append(SimpleUploadedFile(f'{CALC_FILE_PREFIX}.txt', text.encode('utf-8'), content_type='text/plain'))

    return {
        'data': {
            'phone': phone,
            'communication_method': 'Телефон',
            'text': text,
            'page': page,
        },
        'files': files,
        'extra_fields': {'ticket_name': title[:249], 'user_name': name},
    }
