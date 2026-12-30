from django.db import transaction

from mcp_gateway.audit import write_audit
from mcp_gateway.exceptions import MCPError
from mcp_gateway.policy import readable_fields, require_action, require_fields
from mcp_gateway.services.common import (
    clamp_page_size,
    clip_text,
    ensure_object_limit,
    json_safe,
    prepare_operation,
    values_equal,
)
from products.models import Category, Subcategory, Subsubcategory

LEVELS = {
    'category': (Category, None),
    'subcategory': (Subcategory, 'category'),
    'subsubcategory': (Subsubcategory, 'subcategory'),
}
TEXT_FIELDS = {
    'name', 'description', 'slug', 'seo_title', 'seo_description', 'seo_keywords',
    'seo_tags', 'alt_image', 'title_image',
}
INT_FIELDS = {'position', 'parent_id'}
BOOL_FIELDS = {'in_navigation', 'meta_robots'}


def _model(level):
    if level not in LEVELS:
        raise MCPError('Уровень категории: category, subcategory или subsubcategory')
    return LEVELS[level]


def _parent_attr(level):
    parent_name = LEVELS[level][1]
    if parent_name is None:
        return None
    return f'{parent_name}_id'


def _has_field(model, field):
    try:
        model._meta.get_field(field)
        return True
    except Exception:
        return False


def _coerce(model, field, value):
    if field in TEXT_FIELDS:
        if value is None:
            return None
        return clip_text(value, field)
    if field in BOOL_FIELDS:
        if not _has_field(model, field):
            raise MCPError(f'Поле {field} отсутствует на этом уровне')
        if isinstance(value, bool) or value is None:
            return value
        lowered = str(value).lower()
        if lowered in ('1', 'true', 'yes'):
            return True
        if lowered in ('0', 'false', 'no'):
            return False
        raise MCPError(f'Поле {field} должно быть логическим')
    if field in INT_FIELDS:
        if value is None or value == '':
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            raise MCPError(f'Поле {field} должно быть числом')
    raise MCPError(f'Поле {field} нельзя изменить через MCP')


def _read_value(obj, level, field):
    if field == 'level':
        return level
    if field == 'parent_id':
        attr = _parent_attr(level)
        return getattr(obj, attr) if attr else None
    if not _has_field(obj.__class__, field):
        return None
    return json_safe(getattr(obj, field))


def project_category(connection, obj, level):
    payload = {'id': obj.id, 'level': level}
    for field in readable_fields(connection, 'categories'):
        if field in ('id', 'level'):
            continue
        payload[field] = _read_value(obj, level, field)
    return payload


def list_categories(connection, level='category', query='', page=1, page_size=20, client_label=''):
    require_action(connection, 'categories', 'read')
    model, _parent = _model(level)
    size = clamp_page_size(connection, page_size)
    try:
        page_number = max(int(page or 1), 1)
    except (TypeError, ValueError):
        page_number = 1
    qs = model.objects.all().order_by('position', 'id')
    readable = set(readable_fields(connection, 'categories'))
    if query:
        if 'name' not in readable:
            raise MCPError('Поиск недоступен: название закрыто для чтения')
        qs = qs.filter(name__icontains=query)
    total = qs.count()
    offset = (page_number - 1) * size
    items = [project_category(connection, obj, level) for obj in qs[offset:offset + size]]
    write_audit(
        connection=connection,
        tool_name='categories_list',
        entity='categories',
        operation='read',
        changes={'count': len(items), 'level': level, 'total': total},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'total': total, 'page': page_number, 'page_size': size, 'items': items}


def get_category(connection, level, object_id, client_label=''):
    require_action(connection, 'categories', 'read')
    model, _parent = _model(level)
    obj = model.objects.filter(pk=object_id).first()
    if obj is None:
        raise MCPError('Категория не найдена')
    write_audit(
        connection=connection,
        tool_name='categories_get',
        entity='categories',
        object_id=obj.id,
        operation='read',
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': project_category(connection, obj, level)}


def _assign(obj, level, fields):
    model = obj.__class__
    before = {}
    after = {}
    for field, raw in fields.items():
        value = _coerce(model, field, raw)
        if field == 'parent_id':
            attr = _parent_attr(level)
            if attr is None:
                raise MCPError('У категории верхнего уровня нет родителя')
            before[field] = getattr(obj, attr)
            setattr(obj, attr, value)
            after[field] = value
            continue
        if not _has_field(model, field):
            raise MCPError(f'Поле {field} отсутствует на этом уровне')
        before[field] = json_safe(getattr(obj, field)) if obj.pk else None
        setattr(obj, field, value)
        after[field] = json_safe(value)
    return before, after


@transaction.atomic
def create_category(connection, level, fields, client_label=''):
    if not isinstance(fields, dict) or not fields.get('name'):
        raise MCPError('Для создания нужно name')
    require_fields(connection, 'categories', 'create', list(fields))
    model, parent_name = _model(level)
    if parent_name and not fields.get('parent_id'):
        raise MCPError('Для этого уровня нужен parent_id')
    obj = model()
    before, after = _assign(obj, level, fields)
    if not getattr(obj, 'slug', None):
        obj.slug = ''
    obj.save()
    changes = {field: {'old': None, 'new': after[field]} for field in after}
    write_audit(
        connection=connection,
        tool_name='categories_create',
        entity='categories',
        object_id=obj.id,
        operation='create',
        changes=changes,
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': project_category(connection, obj, level)}


@transaction.atomic
def update_category(connection, level, object_id, fields, client_label=''):
    if not isinstance(fields, dict) or not fields:
        raise MCPError('Нужен непустой набор полей')
    require_fields(connection, 'categories', 'update', list(fields))
    model, _parent = _model(level)
    obj = model.objects.select_for_update().filter(pk=object_id).first()
    if obj is None:
        raise MCPError('Категория не найдена')
    before, after = _assign(obj, level, fields)
    obj.save()
    changes = {field: {'old': before[field], 'new': after[field]} for field in after}
    write_audit(
        connection=connection,
        tool_name='categories_update',
        entity='categories',
        object_id=obj.id,
        operation='update',
        changes=changes,
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': project_category(connection, obj, level), 'changes': changes}


def prepare_category_delete(connection, level, ids, client_label=''):
    if not isinstance(ids, list) or not ids:
        raise MCPError('Нужен список id')
    ensure_object_limit(connection, len(ids))
    require_action(connection, 'categories', 'delete')
    model, _parent = _model(level)
    items = []
    for object_id in ids:
        obj = model.objects.filter(pk=object_id).first()
        if obj is None:
            raise MCPError(f'Категория {object_id} не найдена')
        items.append({'id': obj.id, 'level': level, 'name': obj.name})
    return prepare_operation(
        connection,
        'categories_prepare_delete',
        'categories',
        {'level': level, 'items': [{'id': item['id'], 'base': {'name': item['name']}} for item in items]},
        {'items': items},
        client_label=client_label,
    )


def apply_category_delete(connection, payload, client_label=''):
    require_action(connection, 'categories', 'delete')
    level = payload.get('level')
    model, _parent = _model(level)
    results = []
    ok_count = 0
    for item in payload.get('items') or []:
        object_id = item.get('id')
        base = item.get('base') or {}
        try:
            with transaction.atomic():
                obj = model.objects.select_for_update().filter(pk=object_id).first()
                if obj is None:
                    raise MCPError('Категория не найдена')
                if base and not values_equal(obj.name, base.get('name')):
                    raise MCPError('Данные категории изменились')
                snapshot = {'name': obj.name, 'level': level}
                obj.delete()
            write_audit(
                connection=connection,
                tool_name='categories_prepare_delete',
                entity='categories',
                object_id=object_id,
                operation='delete',
                changes={'old': snapshot, 'new': None},
                result='ok',
                client_label=client_label,
            )
            ok_count += 1
            results.append({'id': object_id, 'ok': True})
        except MCPError as exc:
            results.append({'id': object_id, 'ok': False, 'error': exc.message})
    status = 'ok' if ok_count == len(results) else ('partial' if ok_count else 'error')
    return {'ok': ok_count > 0, 'status': status, 'items': results}
