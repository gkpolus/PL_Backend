import base64

from django.core.files.base import ContentFile
from django.db import transaction

from blog.models import Article
from mcp_gateway.audit import write_audit
from mcp_gateway.exceptions import MCPError, MCPLimitError
from mcp_gateway.policy import require_action
from mcp_gateway.services.common import clamp_page_size, ensure_object_limit, prepare_operation
from products.models import Document, Product, ProductDocument, ProductImage

MAX_BYTES = 5 * 1024 * 1024
KINDS = ('product_image', 'product_document', 'document', 'article_image')


def _file_url(field):
    if not field:
        return ''
    try:
        return field.url
    except Exception:
        return ''


def _row(kind, obj):
    if kind == 'product_image':
        return {'id': obj.id, 'kind': kind, 'name': '', 'owner_id': obj.product_id, 'url': _file_url(obj.image)}
    if kind == 'product_document':
        return {'id': obj.id, 'kind': kind, 'name': obj.name or '', 'owner_id': obj.product_id, 'url': _file_url(obj.file)}
    if kind == 'document':
        return {'id': obj.id, 'kind': kind, 'name': obj.name or '', 'owner_id': obj.category_id, 'url': _file_url(obj.document)}
    return {'id': obj.id, 'kind': kind, 'name': obj.title or '', 'owner_id': obj.id, 'url': _file_url(obj.image)}


def list_media(connection, kind='product_image', owner_id=None, page=1, page_size=20, client_label=''):
    require_action(connection, 'media', 'read')
    if kind not in KINDS:
        raise MCPError('Неизвестный вид медиа')
    size = clamp_page_size(connection, page_size)
    try:
        page_number = max(int(page or 1), 1)
    except (TypeError, ValueError):
        page_number = 1
    if kind == 'product_image':
        qs = ProductImage.objects.all().order_by('-id')
        if owner_id:
            qs = qs.filter(product_id=owner_id)
    elif kind == 'product_document':
        qs = ProductDocument.objects.all().order_by('-id')
        if owner_id:
            qs = qs.filter(product_id=owner_id)
    elif kind == 'document':
        qs = Document.objects.all().order_by('-id')
        if owner_id:
            qs = qs.filter(category_id=owner_id)
    else:
        qs = Article.objects.exclude(image='').order_by('-id')
        if owner_id:
            qs = qs.filter(pk=owner_id)
    total = qs.count()
    offset = (page_number - 1) * size
    items = [_row(kind, obj) for obj in qs[offset:offset + size]]
    write_audit(
        connection=connection,
        tool_name='media_list',
        entity='media',
        operation='read',
        changes={'count': len(items), 'kind': kind, 'total': total},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'total': total, 'page': page_number, 'page_size': size, 'items': items}


def get_media(connection, kind, object_id, client_label=''):
    require_action(connection, 'media', 'read')
    obj = _get(kind, object_id)
    write_audit(
        connection=connection,
        tool_name='media_get',
        entity='media',
        object_id=object_id,
        operation='read',
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': _row(kind, obj)}


def _get(kind, object_id):
    if kind == 'product_image':
        obj = ProductImage.objects.filter(pk=object_id).first()
    elif kind == 'product_document':
        obj = ProductDocument.objects.filter(pk=object_id).first()
    elif kind == 'document':
        obj = Document.objects.filter(pk=object_id).first()
    elif kind == 'article_image':
        obj = Article.objects.filter(pk=object_id).first()
    else:
        raise MCPError('Неизвестный вид медиа')
    if obj is None:
        raise MCPError('Файл не найден')
    return obj


def _decode(content_base64):
    if not content_base64:
        raise MCPError('Нужно содержимое файла')
    try:
        raw = base64.b64decode(content_base64, validate=True)
    except Exception:
        raise MCPError('Содержимое файла должно быть base64')
    if len(raw) > MAX_BYTES:
        raise MCPLimitError('Файл больше 5 МБ')
    if not raw:
        raise MCPError('Пустой файл')
    return raw


@transaction.atomic
def upload_media(connection, kind, owner_id, filename, content_base64, name='', client_label=''):
    require_action(connection, 'media', 'create')
    if kind not in KINDS:
        raise MCPError('Неизвестный вид медиа')
    safe_name = (filename or 'file').replace('/', '').replace('\\', '')[-120:]
    raw = _decode(content_base64)
    if kind == 'product_image':
        if not Product.objects.filter(pk=owner_id).exists():
            raise MCPError('Товар не найден')
        obj = ProductImage(product_id=owner_id)
        obj.image.save(safe_name, ContentFile(raw), save=True)
    elif kind == 'product_document':
        if not Product.objects.filter(pk=owner_id).exists():
            raise MCPError('Товар не найден')
        obj = ProductDocument(product_id=owner_id, name=name or safe_name)
        obj.file.save(safe_name, ContentFile(raw), save=True)
    elif kind == 'document':
        obj = Document(name=name or safe_name, category_id=owner_id or None)
        obj.document.save(safe_name, ContentFile(raw), save=True)
    else:
        obj = Article.objects.select_for_update().filter(pk=owner_id).first()
        if obj is None:
            raise MCPError('Статья не найдена')
        obj.image.save(safe_name, ContentFile(raw), save=True)
    write_audit(
        connection=connection,
        tool_name='media_upload',
        entity='media',
        object_id=obj.id,
        operation='create',
        changes={'kind': kind, 'name': name or safe_name, 'owner_id': owner_id},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': _row(kind, obj)}


def prepare_media_delete(connection, kind, ids, client_label=''):
    if kind not in KINDS:
        raise MCPError('Неизвестный вид медиа')
    if not isinstance(ids, list) or not ids:
        raise MCPError('Нужен список id')
    ensure_object_limit(connection, len(ids))
    require_action(connection, 'media', 'delete')
    items = []
    for object_id in ids:
        obj = _get(kind, object_id)
        row = _row(kind, obj)
        items.append(row)
    return prepare_operation(
        connection,
        'media_prepare_delete',
        'media',
        {'kind': kind, 'items': [{'id': item['id']} for item in items]},
        {'items': items},
        client_label=client_label,
    )


def apply_media_delete(connection, payload, client_label=''):
    require_action(connection, 'media', 'delete')
    kind = payload.get('kind')
    results = []
    ok_count = 0
    for item in payload.get('items') or []:
        object_id = item.get('id')
        try:
            with transaction.atomic():
                obj = _get(kind, object_id)
                if kind == 'article_image':
                    obj.image.delete(save=True)
                else:
                    obj.delete()
            write_audit(
                connection=connection,
                tool_name='media_prepare_delete',
                entity='media',
                object_id=object_id,
                operation='delete',
                changes={'kind': kind, 'old': object_id, 'new': None},
                result='ok',
                client_label=client_label,
            )
            ok_count += 1
            results.append({'id': object_id, 'ok': True})
        except MCPError as exc:
            results.append({'id': object_id, 'ok': False, 'error': exc.message})
    status = 'ok' if ok_count == len(results) else ('partial' if ok_count else 'error')
    return {'ok': ok_count > 0, 'status': status, 'items': results}
