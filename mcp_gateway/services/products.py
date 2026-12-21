from django.db import transaction
from django.db.models import Q

from mcp_gateway.audit import write_audit
from mcp_gateway.exceptions import MCPDenied, MCPError
from mcp_gateway.policy import clear_policy_cache, field_allowed, readable_fields, require_action, require_fields
from mcp_gateway.services.common import (
    clamp_page_size,
    clip_text,
    ensure_object_limit,
    json_safe,
    prepare_operation,
    values_equal,
)
from mcp_gateway.services.characteristics import product_characteristics_payload, set_product_characteristic
from faqs.services import faq_rows, faq_warnings, parse_faq_pairs, replace_faq
from products.models import Brand, Category, Manufacturer, Product, Subcategory, Subsubcategory, Tag

SCALAR_FIELDS = {
    'name', 'article', 'slug', 'description', 'content',
    'price', 'discount', 'price_m2', 'price_m3', 'price_kg', 'price_li',
    'product_count', 'price_on_request', 'hit', 'sale', 'type',
    'seo_title', 'seo_description', 'seo_keywords', 'seo_tags',
    'alt_image', 'title_image', 'meta_robots',
    'brand_id', 'manufacturer_id', 'sub_subcategory_id',
}
INT_FIELDS = {
    'price', 'discount', 'price_m2', 'price_m3', 'price_kg', 'price_li',
    'product_count', 'brand_id', 'manufacturer_id', 'sub_subcategory_id',
}
BOOL_FIELDS = {'price_on_request', 'hit', 'sale', 'meta_robots'}
RELATION_FIELDS = {'category_ids', 'subcategory_ids', 'tag_ids'}
# Колонки загрузочной таблицы. Права проверяются по каноническому полю справа.
SHEET_ALIASES = {
    'brand': 'brand_id',
    'manufacturer': 'manufacturer_id',
    'category_slugs': 'category_ids',
    'subcategory_slugs': 'subcategory_ids',
    'sub_subcategory_slug': 'sub_subcategory_id',
    'tags': 'tag_ids',
}
ORDERING = {
    'id': 'id',
    '-id': '-id',
    'name': 'name',
    '-name': '-name',
    'article': 'article',
    '-article': '-article',
    'price': 'price',
    '-price': '-price',
}


def _coerce(field, value):
    if field in ('description', 'name', 'article', 'slug', 'type', 'seo_title', 'seo_description', 'seo_keywords', 'seo_tags', 'alt_image', 'title_image'):
        if value is None:
            return None
        text = clip_text(value, field)
        if field == 'type' and text not in dict(Product.PRODUCT_TYPE):
            raise MCPError('Неизвестный тип товара')
        return text
    if field == 'content':
        return clip_text(value, field)
    if field in BOOL_FIELDS:
        if isinstance(value, bool) or value is None:
            return value
        if str(value).lower() in ('1', 'true', 'yes'):
            return True
        if str(value).lower() in ('0', 'false', 'no'):
            return False
        raise MCPError(f'Поле {field} должно быть логическим')
    if field in INT_FIELDS:
        if value is None or value == '':
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            raise MCPError(f'Поле {field} должно быть числом')
    if field in RELATION_FIELDS:
        if value is None:
            return []
        if not isinstance(value, list):
            raise MCPError(f'Поле {field} должно быть списком id')
        try:
            return [int(item) for item in value]
        except (TypeError, ValueError):
            raise MCPError(f'Поле {field} должно быть списком id')
    raise MCPError(f'Поле {field} нельзя изменить через MCP')


def _fold_name(value):
    text = str(value or '').strip().casefold()
    for left, right in (('«', '"'), ('»', '"'), ('“', '"'), ('”', '"')):
        text = text.replace(left, right)
    return ' '.join(text.split())


def _split_values(value):
    if value is None or value == '':
        return []
    if isinstance(value, (list, tuple)):
        return [item for item in value if item not in (None, '')]
    if isinstance(value, str) and (',' in value or ';' in value):
        return [part.strip() for part in value.replace(';', ',').split(',') if part.strip()]
    return [value]


def _lookup_id(model, value, label):
    if value is None or value == '':
        return None
    if isinstance(value, bool):
        raise MCPError(f'{label}: ожидается id или название')
    if isinstance(value, int) or (isinstance(value, str) and str(value).strip().isdigit()):
        found = model.objects.filter(pk=int(value)).first()
        if found is None:
            raise MCPError(f'{label} с id {value} не найден')
        return found.id
    text = str(value).strip()
    has_slug = any(field.name == 'slug' for field in model._meta.fields)
    query = Q(name__iexact=text)
    if has_slug:
        query |= Q(slug__iexact=text)
    found = list(model.objects.filter(query)[:2])
    if len(found) == 1:
        return found[0].id
    folded = _fold_name(text)
    columns = ['id', 'name'] + (['slug'] if has_slug else [])
    matches = []
    for row in model.objects.all().only(*columns):
        names = [_fold_name(row.name)]
        if has_slug:
            names.append(_fold_name(row.slug))
        if folded in names:
            matches.append(row)
    if len(matches) == 1:
        return matches[0].id
    if not matches:
        raise MCPError(f'{label} «{text}» не найден')
    raise MCPError(f'{label} «{text}» найден несколько раз')


def _canonicalize(fields):
    canonical = {}
    characteristics = None
    faq = None
    faq_set = False
    for key, value in fields.items():
        if key == 'characteristics':
            characteristics = value
            continue
        if key == 'faq':
            faq = value
            faq_set = True
            continue
        target = SHEET_ALIASES.get(key, key)
        if target in canonical:
            raise MCPError(f'Поле {key} дублирует {target}')
        canonical[target] = value
    return canonical, _parse_characteristics(characteristics), faq, faq_set


def _parse_faq(raw):
    try:
        pairs, duplicates = parse_faq_pairs(raw)
    except ValueError as exc:
        raise MCPError(str(exc))
    return pairs, duplicates


def _parse_characteristics(raw):
    if raw is None:
        return None
    items = []
    if isinstance(raw, dict):
        source = []
        for name, value in raw.items():
            if isinstance(value, dict):
                source.append({'characteristic_name': name, **value})
            else:
                source.append({'characteristic_name': name, 'value': value})
    elif isinstance(raw, list):
        source = raw
    else:
        raise MCPError('characteristics должен быть списком или объектом «название: значение»')
    for index, item in enumerate(source, start=1):
        if not isinstance(item, dict):
            raise MCPError('Элемент characteristics должен быть объектом')
        name = item.get('characteristic_name') or item.get('name') or item.get('characteristic')
        value = item.get('value')
        if not str(name or '').strip() or value in (None, ''):
            continue
        items.append({
            'characteristic_name': str(name).strip(),
            'value': value,
            'unit_name': item.get('unit_name') or item.get('unit') or '',
            'position': item.get('position') or index,
        })
    return items


def _resolve_references(fields):
    if 'brand_id' in fields:
        fields['brand_id'] = _lookup_id(Brand, fields['brand_id'], 'Бренд')
    if 'manufacturer_id' in fields:
        fields['manufacturer_id'] = _lookup_id(Manufacturer, fields['manufacturer_id'], 'Производитель')
    if 'sub_subcategory_id' in fields:
        fields['sub_subcategory_id'] = _lookup_id(Subsubcategory, fields['sub_subcategory_id'], 'Подкатегория третьего уровня')
    for field, model, label in (
        ('category_ids', Category, 'Категория'),
        ('subcategory_ids', Subcategory, 'Подкатегория'),
        ('tag_ids', Tag, 'Тег'),
    ):
        if field in fields:
            fields[field] = [_lookup_id(model, item, label) for item in _split_values(fields[field])]


def _prepare_write(connection, fields, action):
    if not isinstance(fields, dict):
        raise MCPError('Нужен объект полей')
    canonical, characteristics, faq_raw, faq_set = _canonicalize(fields)
    faq = None
    faq_duplicates = 0
    if faq_set:
        faq, faq_duplicates = _parse_faq(faq_raw)
    if action == 'create':
        if not canonical.get('name') or not canonical.get('article'):
            raise MCPError('Для создания нужны name и article')
        require_fields(connection, 'products', 'create', [field for field in canonical if field != 'name'])
        require_fields(connection, 'products', 'create', ['name'])
    elif not canonical and characteristics is None and not faq_set:
        raise MCPError('Нужен непустой набор полей')
    elif canonical:
        require_fields(connection, 'products', action, list(canonical))
    if characteristics is not None and not field_allowed(connection, 'products', 'update', 'characteristics'):
        raise MCPDenied('Поле characteristics закрыто для этого подключения')
    if faq_set and not field_allowed(connection, 'products', action if action == 'create' else 'update', 'faq'):
        raise MCPDenied('Поле faq закрыто для этого подключения')
    _resolve_references(canonical)
    return canonical, characteristics, faq, faq_duplicates


def _apply_characteristics(connection, product, characteristics, client_label):
    if not characteristics:
        return
    for item in characteristics:
        set_product_characteristic(
            connection,
            product.id,
            item['value'],
            characteristic_name=item['characteristic_name'],
            unit_name=item['unit_name'] or None,
            position=item['position'],
            create_missing=field_allowed(connection, 'characteristics', 'create', 'name'),
            client_label=client_label,
        )


def _snapshot(product, fields):
    data = {}
    for field in fields:
        if field == 'category_ids':
            data[field] = list(product.category.values_list('id', flat=True))
        elif field == 'subcategory_ids':
            data[field] = list(product.subcategory.values_list('id', flat=True))
        elif field == 'tag_ids':
            data[field] = list(product.tags.values_list('id', flat=True))
        elif field == 'characteristics':
            data[field] = product_characteristics_payload(product)
        elif field == 'faq':
            data[field] = faq_rows(product)
        else:
            data[field] = json_safe(getattr(product, field))
    return data


def project_product(connection, product):
    fields = readable_fields(connection, 'products')
    payload = {'id': product.id}
    for field in fields:
        if field == 'id':
            continue
        if field == 'category_ids':
            payload[field] = list(product.category.values_list('id', flat=True))
        elif field == 'subcategory_ids':
            payload[field] = list(product.subcategory.values_list('id', flat=True))
        elif field == 'tag_ids':
            payload[field] = list(product.tags.values_list('id', flat=True))
        elif field == 'characteristics':
            payload[field] = product_characteristics_payload(product)
        elif field == 'faq':
            payload[field] = faq_rows(product)
        else:
            payload[field] = json_safe(getattr(product, field, None))
    return payload


def _base_queryset():
    return Product.objects.all().prefetch_related(
        'category',
        'subcategory',
        'faq',
        'dynamic_parameter_values__dynamic_parameter',
        'dynamic_parameter_values__type',
    )


def list_products(connection, query='', page=1, page_size=20, ordering='-id', category_id=None, client_label='', tool_name='products_list'):
    require_action(connection, 'products', 'read')
    readable = set(readable_fields(connection, 'products'))
    size = clamp_page_size(connection, page_size)
    try:
        page_number = max(int(page or 1), 1)
    except (TypeError, ValueError):
        page_number = 1
    order = ORDERING.get(ordering or '-id', '-id')
    sort_field = order.lstrip('-')
    if sort_field not in ('id',) and sort_field not in readable:
        raise MCPError('Сортировка по закрытому полю запрещена')
    qs = _base_queryset()
    if query:
        lookup = Q()
        if 'name' in readable:
            lookup |= Q(name__icontains=query)
        if 'article' in readable:
            lookup |= Q(article__icontains=query)
        if 'slug' in readable:
            lookup |= Q(slug__icontains=query)
        if not lookup:
            raise MCPError('Поиск недоступен: текстовые поля закрыты для чтения')
        qs = qs.filter(lookup)
    if category_id not in (None, ''):
        if 'category_ids' not in readable:
            raise MCPError('Фильтр по категории закрыт')
        qs = qs.filter(category__id=int(category_id))
    total = qs.count()
    offset = (page_number - 1) * size
    items = [_snapshot(product, readable) | {'id': product.id} for product in qs.order_by(order)[offset:offset + size]]
    write_audit(
        connection=connection,
        tool_name=tool_name,
        entity='products',
        operation='read',
        changes={'count': len(items), 'total': total},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'total': total, 'page': page_number, 'page_size': size, 'items': items}


def get_product(connection, product_id, client_label=''):
    require_action(connection, 'products', 'read')
    product = _base_queryset().filter(pk=product_id).first()
    if product is None:
        raise MCPError('Товар не найден')
    payload = project_product(connection, product)
    write_audit(
        connection=connection,
        tool_name='products_get',
        entity='products',
        object_id=product.id,
        operation='read',
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': payload}


def _apply_fields(product, fields):
    before = {}
    after = {}
    relations = {}
    for field, raw in fields.items():
        value = _coerce(field, raw)
        if field == 'category_ids':
            before[field] = list(product.category.values_list('id', flat=True)) if product.pk else []
            relations[field] = value
            after[field] = value
            continue
        if field == 'subcategory_ids':
            before[field] = list(product.subcategory.values_list('id', flat=True)) if product.pk else []
            relations[field] = value
            after[field] = value
            continue
        if field == 'tag_ids':
            before[field] = list(product.tags.values_list('id', flat=True)) if product.pk else []
            relations[field] = value
            after[field] = value
            continue
        current = getattr(product, field) if product.pk or field in product.__dict__ else None
        before[field] = json_safe(current)
        setattr(product, field, value)
        after[field] = json_safe(value)
    return before, after, relations


def _save_relations(product, relations):
    if 'category_ids' in relations:
        product.category.set(relations['category_ids'])
    if 'subcategory_ids' in relations:
        product.subcategory.set(relations['subcategory_ids'])
    if 'tag_ids' in relations:
        product.tags.set(relations['tag_ids'])


@transaction.atomic
def update_product(connection, product_id, fields, client_label='', tool_name='products_update'):
    fields, characteristics, faq, faq_duplicates = _prepare_write(connection, fields, 'update')
    product = Product.objects.select_for_update().filter(pk=product_id).first()
    if product is None:
        raise MCPError('Товар не найден')
    before, after, relations = _apply_fields(product, fields)
    product.save()
    _save_relations(product, relations)
    _apply_characteristics(connection, product, characteristics, client_label)
    warnings = []
    if faq is not None:
        before['faq'] = faq_rows(product)
        replace_faq(product, faq)
        after['faq'] = faq
        warnings = faq_warnings(product, faq, faq_duplicates)
    changes = {field: {'old': before[field], 'new': after[field]} for field in after}
    write_audit(
        connection=connection,
        tool_name=tool_name,
        entity='products',
        object_id=product.id,
        operation='update',
        changes=changes,
        result='ok',
        client_label=client_label,
    )
    clear_policy_cache(connection)
    return {'ok': True, 'item': project_product(connection, product), 'changes': changes, 'warnings': warnings}


def prepare_product_update(connection, items, client_label=''):
    if not isinstance(items, list) or not items:
        raise MCPError('Нужен список изменений')
    ensure_object_limit(connection, len(items))
    preview_items = []
    payload_items = []
    for item in items:
        product_id = item.get('id')
        fields, characteristics, faq, faq_duplicates = _prepare_write(connection, item.get('fields') or {}, 'update')
        product = _base_queryset().filter(pk=product_id).first()
        if product is None:
            raise MCPError(f'Товар {product_id} не найден')
        before, after, _relations = _apply_fields(product, fields)
        if faq is not None:
            before['faq'] = faq_rows(product)
            after['faq'] = faq
        preview_items.append({
            'id': product.id,
            'changes': {field: {'old': before[field], 'new': after[field]} for field in after},
            'characteristics': characteristics or [],
            'warnings': faq_warnings(product, faq, faq_duplicates) if faq is not None else [],
        })
        payload_items.append({
            'id': product.id,
            'fields': fields,
            'characteristics': characteristics or [],
            'faq': faq,
            'base': before,
        })
    return prepare_operation(
        connection,
        'products_prepare_update',
        'products',
        {'items': payload_items},
        {'items': preview_items},
        client_label=client_label,
    )


def apply_product_update(connection, payload, client_label=''):
    results = []
    ok_count = 0
    for item in payload.get('items') or []:
        product_id = item.get('id')
        base = item.get('base') or {}
        try:
            raw_fields = dict(item.get('fields') or {})
            if item.get('characteristics') and 'characteristics' not in raw_fields:
                raw_fields['characteristics'] = item.get('characteristics')
            if item.get('faq') is not None and 'faq' not in raw_fields:
                raw_fields['faq'] = item.get('faq')
            fields, characteristics, faq, _faq_duplicates = _prepare_write(connection, raw_fields, 'update')
            with transaction.atomic():
                product = Product.objects.select_for_update().filter(pk=product_id).first()
                if product is None:
                    raise MCPError('Товар не найден')
                live = {}
                for field in fields:
                    if field == 'category_ids':
                        live[field] = list(product.category.values_list('id', flat=True))
                    elif field == 'subcategory_ids':
                        live[field] = list(product.subcategory.values_list('id', flat=True))
                    elif field == 'tag_ids':
                        live[field] = list(product.tags.values_list('id', flat=True))
                    else:
                        live[field] = json_safe(getattr(product, field))
                if faq is not None:
                    live['faq'] = faq_rows(product)
                conflicts = [field for field in list(fields) + (['faq'] if faq is not None else []) if field in base and not values_equal(live[field], base[field])]
                if conflicts:
                    raise MCPError('Данные изменились: ' + ', '.join(conflicts))
                before, after, relations = _apply_fields(product, fields)
                product.save()
                _save_relations(product, relations)
                _apply_characteristics(connection, product, characteristics, client_label)
                if faq is not None:
                    replace_faq(product, faq)
            changes = {field: {'old': before[field], 'new': after[field]} for field in after}
            write_audit(
                connection=connection,
                tool_name='products_prepare_update',
                entity='products',
                object_id=product_id,
                operation='update',
                changes=changes,
                result='ok',
                client_label=client_label,
            )
            ok_count += 1
            results.append({'id': product_id, 'ok': True})
        except MCPError as exc:
            write_audit(
                connection=connection,
                tool_name='products_prepare_update',
                entity='products',
                object_id=product_id,
                operation='update',
                result='error',
                error=exc.message,
                client_label=client_label,
            )
            results.append({'id': product_id, 'ok': False, 'error': exc.message})
    status = 'ok' if ok_count == len(results) else ('partial' if ok_count else 'error')
    return {'ok': ok_count > 0, 'status': status, 'items': results}


@transaction.atomic
def create_product(connection, fields, client_label=''):
    require_action(connection, 'products', 'create')
    fields, characteristics, faq, _faq_duplicates = _prepare_write(connection, fields, 'create')
    product = Product(price=0, product_count=1)
    before, after, relations = _apply_fields(product, fields)
    if not product.slug:
        product.slug = ''
    product.save()
    _save_relations(product, relations)
    _apply_characteristics(connection, product, characteristics, client_label)
    if faq is not None:
        replace_faq(product, faq)
        after['faq'] = faq
    changes = {field: {'old': None, 'new': after[field]} for field in after}
    write_audit(
        connection=connection,
        tool_name='products_create',
        entity='products',
        object_id=product.id,
        operation='create',
        changes=changes,
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': project_product(connection, product)}


def prepare_product_delete(connection, ids, client_label=''):
    if not isinstance(ids, list) or not ids:
        raise MCPError('Нужен список id')
    ensure_object_limit(connection, len(ids))
    require_action(connection, 'products', 'delete')
    items = []
    for product_id in ids:
        product = Product.objects.filter(pk=product_id).first()
        if product is None:
            raise MCPError(f'Товар {product_id} не найден')
        items.append({'id': product.id, 'name': product.name, 'article': product.article})
    return prepare_operation(
        connection,
        'products_prepare_delete',
        'products',
        {'items': [{'id': item['id'], 'base': {'name': item['name'], 'article': item['article']}} for item in items]},
        {'items': items},
        client_label=client_label,
    )


def apply_product_delete(connection, payload, client_label=''):
    require_action(connection, 'products', 'delete')
    results = []
    ok_count = 0
    for item in payload.get('items') or []:
        product_id = item.get('id')
        base = item.get('base') or {}
        try:
            with transaction.atomic():
                product = Product.objects.select_for_update().filter(pk=product_id).first()
                if product is None:
                    raise MCPError('Товар не найден')
                if base and (product.name != base.get('name') or product.article != base.get('article')):
                    raise MCPError('Данные товара изменились')
                snapshot = {'name': product.name, 'article': product.article}
                product.delete()
            write_audit(
                connection=connection,
                tool_name='products_prepare_delete',
                entity='products',
                object_id=product_id,
                operation='delete',
                changes={'old': snapshot, 'new': None},
                result='ok',
                client_label=client_label,
            )
            ok_count += 1
            results.append({'id': product_id, 'ok': True})
        except MCPError as exc:
            results.append({'id': product_id, 'ok': False, 'error': exc.message})
    status = 'ok' if ok_count == len(results) else ('partial' if ok_count else 'error')
    return {'ok': ok_count > 0, 'status': status, 'items': results}


def _require_faq_read(connection):
    require_action(connection, 'products', 'read')
    if not field_allowed(connection, 'products', 'read', 'faq'):
        raise MCPDenied('Поле faq закрыто для этого подключения')


def _same_article(product, article):
    expected = str(article or '').strip()
    if not expected:
        raise MCPError('Нужен артикул')
    if (product.article or '').strip() != expected:
        raise MCPError(f'Артикул не совпадает с товаром {product.id}: в базе «{product.article}»')


def export_product_faq(connection, query='', ids=None, articles=None, page=1, page_size=50, client_label=''):
    _require_faq_read(connection)
    size = clamp_page_size(connection, page_size)
    try:
        page_number = max(int(page or 1), 1)
    except (TypeError, ValueError):
        page_number = 1
    qs = Product.objects.prefetch_related('faq').order_by('id')
    if ids:
        if not isinstance(ids, list):
            raise MCPError('ids должен быть списком')
        qs = qs.filter(id__in=ids)
    if articles:
        if not isinstance(articles, list):
            raise MCPError('articles должен быть списком')
        qs = qs.filter(article__in=[str(item).strip() for item in articles if str(item).strip()])
    if query:
        qs = qs.filter(Q(article__icontains=query) | Q(name__icontains=query))
    total = qs.count()
    offset = (page_number - 1) * size
    items = []
    for product in qs[offset:offset + size]:
        rows = faq_rows(product)
        items.append({
            'id': product.id,
            'article': product.article,
            'name': product.name,
            'faq': rows,
            'warnings': faq_warnings(product, rows),
        })
    write_audit(
        connection=connection,
        tool_name='products_faq_export',
        entity='products',
        operation='read',
        changes={'count': len(items), 'total': total},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'total': total, 'page': page_number, 'page_size': size, 'items': items}


def update_product_faq_batch(connection, items, client_label=''):
    if not isinstance(items, list) or not items:
        raise MCPError('Нужен список товаров')
    ensure_object_limit(connection, len(items))
    require_fields(connection, 'products', 'update', ['faq'])
    results = []
    ok_count = 0
    for index, item in enumerate(items, start=1):
        product_id = None
        article = ''
        try:
            if not isinstance(item, dict):
                raise MCPError('Элемент должен быть объектом')
            product_id = item.get('id') or item.get('product_id')
            article = str(item.get('article') or '').strip()
            pairs, duplicates = _parse_faq(item.get('faq'))
            with transaction.atomic():
                product = Product.objects.select_for_update().filter(pk=product_id).first()
                if product is None:
                    raise MCPError('Товар не найден')
                _same_article(product, article)
                replace_faq(product, pairs)
            warnings = faq_warnings(product, pairs, duplicates)
            write_audit(
                connection=connection,
                tool_name='products_faq_update',
                entity='products',
                object_id=product.id,
                operation='update',
                changes={'faq_count': len(pairs), 'warnings': warnings},
                result='ok',
                client_label=client_label,
            )
            ok_count += 1
            results.append({
                'id': product.id,
                'article': product.article,
                'name': product.name,
                'ok': True,
                'faq_count': len(pairs),
                'warnings': warnings,
            })
        except MCPError as exc:
            write_audit(
                connection=connection,
                tool_name='products_faq_update',
                entity='products',
                object_id=product_id,
                operation='update',
                result='error',
                error=exc.message,
                client_label=client_label,
            )
            results.append({
                'index': index,
                'id': product_id,
                'article': article,
                'ok': False,
                'error': exc.message,
            })
    status = 'ok' if ok_count == len(results) else ('partial' if ok_count else 'error')
    return {'ok': ok_count > 0, 'status': status, 'items': results}
