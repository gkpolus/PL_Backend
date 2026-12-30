from django.db import transaction
from django.db.models import Q

from mcp_gateway.audit import write_audit
from mcp_gateway.exceptions import MCPDenied, MCPError
from mcp_gateway.policy import field_allowed, require_action, require_fields
from mcp_gateway.services.common import clamp_page_size, clip_text, json_safe, prepare_operation
from products.models import (
    DynamicParameter,
    DynemicParametrType,
    Product,
    ProductDynamicParameterValue,
)

PARAM_TYPES = dict(DynamicParameter._meta.get_field('param_type').choices)
COMPARE_DIRS = dict(DynamicParameter.COMPARE_DIRECTION)


def serialize_value(row):
    return {
        'id': row.id,
        'product_id': row.product_id,
        'characteristic_id': row.dynamic_parameter_id,
        'characteristic_name': row.dynamic_parameter.name if row.dynamic_parameter_id else None,
        'value': row.value,
        'unit_id': row.type_id,
        'unit_name': row.type.name if row.type_id else None,
        'position': row.position,
    }


def serialize_kind(row):
    return {
        'id': row.id,
        'kind': 'kind',
        'name': row.name,
        'param_type': row.param_type,
        'position': row.position,
        'show_in_compare': row.show_in_compare,
        'compare_direction': row.compare_direction,
        'group_id': row.group_id,
        'unit_ids': list(row.parametrs.values_list('id', flat=True)),
        'unit_names': list(row.parametrs.values_list('name', flat=True)),
    }


def serialize_unit(row):
    return {
        'id': row.id,
        'kind': 'unit',
        'name': row.name,
        'parameter_ids': list(row.type.values_list('id', flat=True)),
        'parameter_names': list(row.type.values_list('name', flat=True)),
    }


def product_characteristics_payload(product):
    cache = getattr(product, '_prefetched_objects_cache', None) or {}
    if 'dynamic_parameter_values' in cache:
        rows = sorted(product.dynamic_parameter_values.all(), key=lambda row: (row.position, row.id))
    else:
        rows = (
            ProductDynamicParameterValue.objects
            .filter(product=product)
            .select_related('dynamic_parameter', 'type')
            .order_by('position', 'id')
        )
    return [serialize_value(row) for row in rows]


def _require_product_characteristics(connection, action):
    require_action(connection, 'products', action)
    if not field_allowed(connection, 'products', action, 'characteristics'):
        raise MCPDenied('Поле characteristics закрыто для этого подключения')


def list_product_characteristics(connection, product_id, client_label=''):
    _require_product_characteristics(connection, 'read')
    product = Product.objects.filter(pk=product_id).first()
    if product is None:
        raise MCPError('Товар не найден')
    items = product_characteristics_payload(product)
    write_audit(
        connection=connection,
        tool_name='products_characteristics_list',
        entity='products',
        object_id=product.id,
        operation='read',
        changes={'count': len(items)},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'product_id': product.id, 'items': items}


def _resolve_kind(connection, characteristic_id=None, characteristic_name=None, create_missing=False):
    if characteristic_id:
        kind = DynamicParameter.objects.filter(pk=characteristic_id).first()
        if kind is None:
            raise MCPError('Вид характеристики не найден')
        return kind
    name = (characteristic_name or '').strip()
    if not name:
        raise MCPError('Нужен characteristic_id или characteristic_name')
    kind = DynamicParameter.objects.filter(name__iexact=name).first()
    if kind is not None:
        return kind
    if not create_missing:
        raise MCPError(f'Вид характеристики «{name}» не найден. Создайте его или передайте create_missing=true')
    require_action(connection, 'characteristics', 'create')
    require_fields(connection, 'characteristics', 'create', ['name'])
    kind = DynamicParameter(name=name, param_type='text')
    kind.full_clean()
    kind.save()
    write_audit(
        connection=connection,
        tool_name='characteristics_kinds_create',
        entity='characteristics',
        object_id=kind.id,
        operation='create',
        changes={'after': serialize_kind(kind)},
        result='ok',
        client_label='auto',
    )
    return kind


def _resolve_unit(connection, unit_id=None, unit_name=None, kind=None, create_missing=False):
    if unit_id in (None, '', 0) and not (unit_name or '').strip():
        return None
    if unit_id:
        unit = DynemicParametrType.objects.filter(pk=unit_id).first()
        if unit is None:
            raise MCPError('Единица не найдена')
    else:
        name = unit_name.strip()
        unit = DynemicParametrType.objects.filter(name__iexact=name).first()
        if unit is None:
            if not create_missing:
                raise MCPError(f'Единица «{name}» не найдена. Создайте её или передайте create_missing=true')
            require_action(connection, 'characteristics', 'create')
            require_fields(connection, 'characteristics', 'create', ['name'])
            unit = DynemicParametrType(name=name)
            unit.full_clean()
            unit.save()
            write_audit(
                connection=connection,
                tool_name='characteristics_units_create',
                entity='characteristics',
                object_id=unit.id,
                operation='create',
                changes={'after': serialize_unit(unit)},
                result='ok',
                client_label='auto',
            )
    if kind is not None and not unit.type.filter(pk=kind.id).exists():
        unit.type.add(kind)
    return unit


@transaction.atomic
def set_product_characteristic(
    connection,
    product_id,
    value,
    characteristic_id=None,
    characteristic_name=None,
    unit_id=None,
    unit_name=None,
    position=None,
    row_id=None,
    create_missing=False,
    client_label='',
):
    _require_product_characteristics(connection, 'update')
    product = Product.objects.select_for_update().filter(pk=product_id).first()
    if product is None:
        raise MCPError('Товар не найден')
    kind = _resolve_kind(connection, characteristic_id, characteristic_name, create_missing=create_missing)
    unit = _resolve_unit(connection, unit_id, unit_name, kind=kind, create_missing=create_missing)
    text = clip_text(value, 'value')
    if text is not None:
        text = str(text)[:200]
    row = None
    if row_id:
        row = ProductDynamicParameterValue.objects.select_for_update().filter(pk=row_id, product=product).first()
        if row is None:
            raise MCPError('Значение характеристики не найдено')
    before = serialize_value(row) if row else None
    if row is None:
        row = ProductDynamicParameterValue(product=product)
    row.dynamic_parameter = kind
    row.value = text
    row.type = unit
    if position not in (None, ''):
        try:
            row.position = max(int(position), 0)
        except (TypeError, ValueError):
            raise MCPError('position должно быть числом')
    row.save()
    after = serialize_value(row)
    write_audit(
        connection=connection,
        tool_name='products_characteristic_set',
        entity='products',
        object_id=product.id,
        operation='update' if before else 'create',
        changes={'before': before, 'after': after},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': after}


@transaction.atomic
def delete_product_characteristic(connection, product_id, row_id, client_label=''):
    _require_product_characteristics(connection, 'update')
    product = Product.objects.filter(pk=product_id).first()
    if product is None:
        raise MCPError('Товар не найден')
    row = ProductDynamicParameterValue.objects.select_for_update().filter(pk=row_id, product=product).first()
    if row is None:
        raise MCPError('Значение характеристики не найдено')
    before = serialize_value(row)
    row.delete()
    write_audit(
        connection=connection,
        tool_name='products_characteristic_delete',
        entity='products',
        object_id=product.id,
        operation='delete',
        changes={'before': before},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'deleted': before}


def list_kinds(connection, query='', page=1, page_size=20, client_label=''):
    require_action(connection, 'characteristics', 'read')
    size = clamp_page_size(connection, page_size)
    try:
        page_number = max(int(page or 1), 1)
    except (TypeError, ValueError):
        page_number = 1
    qs = DynamicParameter.objects.all().prefetch_related('parametrs')
    if query:
        qs = qs.filter(name__icontains=query)
    total = qs.count()
    offset = (page_number - 1) * size
    items = [serialize_kind(row) for row in qs.order_by('position', 'name')[offset:offset + size]]
    write_audit(
        connection=connection,
        tool_name='characteristics_kinds_list',
        entity='characteristics',
        operation='read',
        changes={'count': len(items), 'total': total},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'total': total, 'page': page_number, 'page_size': size, 'items': items}


def create_kind(connection, fields, client_label=''):
    require_fields(connection, 'characteristics', 'create', list(fields) or ['name'])
    name = (fields.get('name') or '').strip()
    if not name:
        raise MCPError('Нужно name')
    if DynamicParameter.objects.filter(name__iexact=name).exists():
        raise MCPError('Такой вид характеристики уже есть')
    param_type = fields.get('param_type') or 'text'
    if param_type not in PARAM_TYPES:
        raise MCPError('param_type: checkbox или text')
    compare_direction = fields.get('compare_direction') or DynamicParameter.COMPARE_NONE
    if compare_direction not in COMPARE_DIRS:
        raise MCPError('Некорректный compare_direction')
    kind = DynamicParameter(
        name=name,
        param_type=param_type,
        position=int(fields.get('position') or 0),
        show_in_compare=bool(fields.get('show_in_compare', True)),
        compare_direction=compare_direction,
        group_id=fields.get('group_id') or None,
    )
    kind.full_clean()
    kind.save()
    unit_ids = fields.get('parameter_ids') or fields.get('unit_ids') or []
    if unit_ids:
        kind.parametrs.set(DynemicParametrType.objects.filter(pk__in=unit_ids))
    payload = serialize_kind(kind)
    write_audit(
        connection=connection,
        tool_name='characteristics_kinds_create',
        entity='characteristics',
        object_id=kind.id,
        operation='create',
        changes={'after': payload},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': payload}


@transaction.atomic
def update_kind(connection, kind_id, fields, client_label=''):
    require_fields(connection, 'characteristics', 'update', list(fields))
    kind = DynamicParameter.objects.select_for_update().filter(pk=kind_id).first()
    if kind is None:
        raise MCPError('Вид характеристики не найден')
    before = serialize_kind(kind)
    if 'name' in fields:
        name = (fields.get('name') or '').strip()
        if not name:
            raise MCPError('name не может быть пустым')
        if DynamicParameter.objects.exclude(pk=kind.id).filter(name__iexact=name).exists():
            raise MCPError('Такой вид характеристики уже есть')
        kind.name = name
    if 'param_type' in fields:
        if fields['param_type'] not in PARAM_TYPES:
            raise MCPError('param_type: checkbox или text')
        kind.param_type = fields['param_type']
    if 'position' in fields:
        kind.position = int(fields['position'] or 0)
    if 'show_in_compare' in fields:
        kind.show_in_compare = bool(fields['show_in_compare'])
    if 'compare_direction' in fields:
        if fields['compare_direction'] not in COMPARE_DIRS:
            raise MCPError('Некорректный compare_direction')
        kind.compare_direction = fields['compare_direction']
    if 'group_id' in fields:
        kind.group_id = fields['group_id'] or None
    kind.full_clean()
    kind.save()
    if 'parameter_ids' in fields or 'unit_ids' in fields:
        unit_ids = fields.get('parameter_ids') if 'parameter_ids' in fields else fields.get('unit_ids')
        kind.parametrs.set(DynemicParametrType.objects.filter(pk__in=(unit_ids or [])))
    after = serialize_kind(kind)
    write_audit(
        connection=connection,
        tool_name='characteristics_kinds_update',
        entity='characteristics',
        object_id=kind.id,
        operation='update',
        changes={'before': before, 'after': after},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': after}


def prepare_kind_delete(connection, ids, client_label=''):
    require_action(connection, 'characteristics', 'delete')
    items = []
    for kind_id in ids:
        kind = DynamicParameter.objects.filter(pk=kind_id).first()
        if kind is None:
            raise MCPError(f'Вид {kind_id} не найден')
        usage = ProductDynamicParameterValue.objects.filter(dynamic_parameter=kind).count()
        items.append({'id': kind.id, 'name': kind.name, 'product_values': usage})
    return prepare_operation(
        connection,
        'characteristics_kinds_prepare_delete',
        'characteristics',
        {'items': [{'id': item['id'], 'base': {'name': item['name']}} for item in items]},
        {'items': items},
        client_label=client_label,
    )


def apply_kind_delete(connection, payload, client_label=''):
    require_action(connection, 'characteristics', 'delete')
    results = []
    for item in payload.get('items') or []:
        kind_id = item.get('id')
        try:
            with transaction.atomic():
                kind = DynamicParameter.objects.select_for_update().filter(pk=kind_id).first()
                if kind is None:
                    raise MCPError('Не найден')
                snapshot = serialize_kind(kind)
                kind.delete()
                write_audit(
                    connection=connection,
                    tool_name='characteristics_kinds_prepare_delete',
                    entity='characteristics',
                    object_id=kind_id,
                    operation='delete',
                    changes={'before': snapshot},
                    result='ok',
                    client_label=client_label,
                )
                results.append({'id': kind_id, 'ok': True})
        except MCPError as exc:
            results.append({'id': kind_id, 'ok': False, 'error': exc.message})
    return {'ok': True, 'status': 'applied', 'results': results}


def list_units(connection, query='', page=1, page_size=20, client_label=''):
    require_action(connection, 'characteristics', 'read')
    size = clamp_page_size(connection, page_size)
    try:
        page_number = max(int(page or 1), 1)
    except (TypeError, ValueError):
        page_number = 1
    qs = DynemicParametrType.objects.all().prefetch_related('type')
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(type__name__icontains=query)).distinct()
    total = qs.count()
    offset = (page_number - 1) * size
    items = [serialize_unit(row) for row in qs.order_by('name')[offset:offset + size]]
    write_audit(
        connection=connection,
        tool_name='characteristics_units_list',
        entity='characteristics',
        operation='read',
        changes={'count': len(items), 'total': total},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'total': total, 'page': page_number, 'page_size': size, 'items': items}


def create_unit(connection, fields, client_label=''):
    require_fields(connection, 'characteristics', 'create', list(fields) or ['name'])
    name = (fields.get('name') or '').strip()
    if not name:
        raise MCPError('Нужно name')
    if DynemicParametrType.objects.filter(name__iexact=name).exists():
        raise MCPError('Такая единица уже есть')
    unit = DynemicParametrType(name=name)
    unit.full_clean()
    unit.save()
    parameter_ids = fields.get('parameter_ids') or []
    if parameter_ids:
        unit.type.set(DynamicParameter.objects.filter(pk__in=parameter_ids))
    payload = serialize_unit(unit)
    write_audit(
        connection=connection,
        tool_name='characteristics_units_create',
        entity='characteristics',
        object_id=unit.id,
        operation='create',
        changes={'after': payload},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': payload}


@transaction.atomic
def update_unit(connection, unit_id, fields, client_label=''):
    require_fields(connection, 'characteristics', 'update', list(fields))
    unit = DynemicParametrType.objects.select_for_update().filter(pk=unit_id).first()
    if unit is None:
        raise MCPError('Единица не найдена')
    before = serialize_unit(unit)
    if 'name' in fields:
        name = (fields.get('name') or '').strip()
        if not name:
            raise MCPError('name не может быть пустым')
        if DynemicParametrType.objects.exclude(pk=unit.id).filter(name__iexact=name).exists():
            raise MCPError('Такая единица уже есть')
        unit.name = name
        unit.full_clean()
        unit.save()
    if 'parameter_ids' in fields:
        unit.type.set(DynamicParameter.objects.filter(pk__in=(fields.get('parameter_ids') or [])))
    after = serialize_unit(unit)
    write_audit(
        connection=connection,
        tool_name='characteristics_units_update',
        entity='characteristics',
        object_id=unit.id,
        operation='update',
        changes={'before': before, 'after': after},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': after}


def prepare_unit_delete(connection, ids, client_label=''):
    require_action(connection, 'characteristics', 'delete')
    items = []
    for unit_id in ids:
        unit = DynemicParametrType.objects.filter(pk=unit_id).first()
        if unit is None:
            raise MCPError(f'Единица {unit_id} не найдена')
        usage = ProductDynamicParameterValue.objects.filter(type=unit).count()
        items.append({'id': unit.id, 'name': unit.name, 'product_values': usage})
    return prepare_operation(
        connection,
        'characteristics_units_prepare_delete',
        'characteristics',
        {'items': [{'id': item['id'], 'base': {'name': item['name']}} for item in items]},
        {'items': items},
        client_label=client_label,
    )


def apply_unit_delete(connection, payload, client_label=''):
    require_action(connection, 'characteristics', 'delete')
    results = []
    for item in payload.get('items') or []:
        unit_id = item.get('id')
        try:
            with transaction.atomic():
                unit = DynemicParametrType.objects.select_for_update().filter(pk=unit_id).first()
                if unit is None:
                    raise MCPError('Не найдена')
                snapshot = serialize_unit(unit)
                unit.delete()
                write_audit(
                    connection=connection,
                    tool_name='characteristics_units_prepare_delete',
                    entity='characteristics',
                    object_id=unit_id,
                    operation='delete',
                    changes={'before': snapshot},
                    result='ok',
                    client_label=client_label,
                )
                results.append({'id': unit_id, 'ok': True})
        except MCPError as exc:
            results.append({'id': unit_id, 'ok': False, 'error': exc.message})
    return {'ok': True, 'status': 'applied', 'results': results}
