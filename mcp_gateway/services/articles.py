from django.db import transaction
from django.db.models import Q

from blog.models import Article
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

TEXT_FIELDS = {
    'title', 'slug', 'seo_title', 'seo_description', 'seo_keywords', 'seo_tags',
    'alt_image', 'title_image',
}
INT_FIELDS = {'position', 'article_category_id', 'article_subcategory_id'}
BOOL_FIELDS = {'in_navigation', 'meta_robots'}


def _coerce(field, value):
    if field in TEXT_FIELDS:
        if value is None:
            return None
        return clip_text(value, field)
    if field == 'content':
        value = clip_text(value if value is not None else {'blocks': []}, field)
        if value is None:
            return {'blocks': []}
        if isinstance(value, str):
            raise MCPError('content статьи должен быть объектом Editor.js')
        return value
    if field in BOOL_FIELDS:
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


def project_article(connection, article):
    payload = {'id': article.id}
    for field in readable_fields(connection, 'articles'):
        if field == 'id':
            continue
        payload[field] = json_safe(getattr(article, field, None))
    return payload


def _assign(article, fields):
    before = {}
    after = {}
    for field, raw in fields.items():
        value = _coerce(field, raw)
        before[field] = json_safe(getattr(article, field)) if article.pk else None
        setattr(article, field, value)
        after[field] = json_safe(value)
    return before, after


def list_articles(connection, query='', page=1, page_size=20, client_label='', tool_name='articles_list'):
    require_action(connection, 'articles', 'read')
    readable = set(readable_fields(connection, 'articles'))
    size = clamp_page_size(connection, page_size)
    try:
        page_number = max(int(page or 1), 1)
    except (TypeError, ValueError):
        page_number = 1
    qs = Article.objects.all().order_by('-id')
    if query:
        lookup = Q()
        if 'title' in readable:
            lookup |= Q(title__icontains=query)
        if 'slug' in readable:
            lookup |= Q(slug__icontains=query)
        if not lookup:
            raise MCPError('Поиск недоступен: текстовые поля закрыты для чтения')
        qs = qs.filter(lookup)
    total = qs.count()
    offset = (page_number - 1) * size
    items = [project_article(connection, article) for article in qs[offset:offset + size]]
    write_audit(
        connection=connection,
        tool_name=tool_name,
        entity='articles',
        operation='read',
        changes={'count': len(items), 'total': total},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'total': total, 'page': page_number, 'page_size': size, 'items': items}


def get_article(connection, article_id, client_label=''):
    require_action(connection, 'articles', 'read')
    article = Article.objects.filter(pk=article_id).first()
    if article is None:
        raise MCPError('Статья не найдена')
    write_audit(
        connection=connection,
        tool_name='articles_get',
        entity='articles',
        object_id=article.id,
        operation='read',
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': project_article(connection, article)}


@transaction.atomic
def create_article(connection, fields, client_label=''):
    if not isinstance(fields, dict) or not fields.get('title'):
        raise MCPError('Для создания нужен title')
    require_fields(connection, 'articles', 'create', list(fields))
    article = Article(content=fields.get('content') or {'blocks': []}, title=fields['title'])
    before, after = _assign(article, fields)
    if not article.slug:
        from django.utils.text import slugify
        base = slugify(article.title) or 'article'
        slug = base
        counter = 1
        while Article.objects.filter(slug=slug).exists():
            slug = f'{base}-{counter}'
            counter += 1
        article.slug = slug
    article.save()
    changes = {field: {'old': None, 'new': after[field]} for field in after}
    write_audit(
        connection=connection,
        tool_name='articles_create',
        entity='articles',
        object_id=article.id,
        operation='create',
        changes=changes,
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': project_article(connection, article)}


@transaction.atomic
def update_article(connection, article_id, fields, client_label=''):
    if not isinstance(fields, dict) or not fields:
        raise MCPError('Нужен непустой набор полей')
    require_fields(connection, 'articles', 'update', list(fields))
    article = Article.objects.select_for_update().filter(pk=article_id).first()
    if article is None:
        raise MCPError('Статья не найдена')
    before, after = _assign(article, fields)
    article.save()
    changes = {field: {'old': before[field], 'new': after[field]} for field in after}
    write_audit(
        connection=connection,
        tool_name='articles_update',
        entity='articles',
        object_id=article.id,
        operation='update',
        changes=changes,
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': project_article(connection, article), 'changes': changes}


@transaction.atomic
def publish_article(connection, article_id, published, client_label=''):
    require_action(connection, 'articles', 'publish')
    article = Article.objects.select_for_update().filter(pk=article_id).first()
    if article is None:
        raise MCPError('Статья не найдена')
    if isinstance(published, str):
        published = published.lower() in ('1', 'true', 'yes')
    published = bool(published)
    old = article.in_navigation
    article.in_navigation = published
    article.save(update_fields=['in_navigation'])
    write_audit(
        connection=connection,
        tool_name='articles_publish',
        entity='articles',
        object_id=article.id,
        operation='publish',
        changes={'in_navigation': {'old': old, 'new': published}},
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'item': project_article(connection, article)}


def prepare_article_delete(connection, ids, client_label=''):
    if not isinstance(ids, list) or not ids:
        raise MCPError('Нужен список id')
    ensure_object_limit(connection, len(ids))
    require_action(connection, 'articles', 'delete')
    items = []
    for article_id in ids:
        article = Article.objects.filter(pk=article_id).first()
        if article is None:
            raise MCPError(f'Статья {article_id} не найдена')
        items.append({'id': article.id, 'title': article.title})
    return prepare_operation(
        connection,
        'articles_prepare_delete',
        'articles',
        {'items': [{'id': item['id'], 'base': {'title': item['title']}} for item in items]},
        {'items': items},
        client_label=client_label,
    )


def apply_article_delete(connection, payload, client_label=''):
    require_action(connection, 'articles', 'delete')
    results = []
    ok_count = 0
    for item in payload.get('items') or []:
        article_id = item.get('id')
        base = item.get('base') or {}
        try:
            with transaction.atomic():
                article = Article.objects.select_for_update().filter(pk=article_id).first()
                if article is None:
                    raise MCPError('Статья не найдена')
                if base and not values_equal(article.title, base.get('title')):
                    raise MCPError('Данные статьи изменились')
                snapshot = {'title': article.title}
                article.delete()
            write_audit(
                connection=connection,
                tool_name='articles_prepare_delete',
                entity='articles',
                object_id=article_id,
                operation='delete',
                changes={'old': snapshot, 'new': None},
                result='ok',
                client_label=client_label,
            )
            ok_count += 1
            results.append({'id': article_id, 'ok': True})
        except MCPError as exc:
            results.append({'id': article_id, 'ok': False, 'error': exc.message})
    status = 'ok' if ok_count == len(results) else ('partial' if ok_count else 'error')
    return {'ok': ok_count > 0, 'status': status, 'items': results}
