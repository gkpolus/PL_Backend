from asgiref.sync import sync_to_async

from mcp_gateway.audit import write_audit
from mcp_gateway.context import current_call
from mcp_gateway.exceptions import MCPDenied, MCPError
from mcp_gateway.policy import require_tool
from mcp_gateway.services.articles import (
    create_article,
    get_article,
    list_articles,
    prepare_article_delete,
    publish_article,
    update_article,
)
from mcp_gateway.services.characteristics import (
    create_kind,
    create_unit,
    delete_product_characteristic,
    list_kinds,
    list_product_characteristics,
    list_units,
    prepare_kind_delete,
    prepare_unit_delete,
    set_product_characteristic,
    update_kind,
    update_unit,
)
from mcp_gateway.services.categories import (
    create_category,
    get_category,
    list_categories,
    prepare_category_delete,
    update_category,
)
from mcp_gateway.services.media import get_media, list_media, prepare_media_delete, upload_media
from mcp_gateway.services.operations import apply_operation, cancel_operation, get_operation
from mcp_gateway.services.products import (
    create_product,
    export_product_faq,
    get_product,
    list_products,
    prepare_product_delete,
    prepare_product_update,
    update_product,
    update_product_faq_batch,
)


def _run(tool_name, fn):
    ctx = current_call.get()
    if ctx is None:
        return {'ok': False, 'error': 'Нет подключения'}
    connection = ctx.connection
    label = ctx.client_label
    try:
        require_tool(connection, tool_name)
        return fn(connection, label)
    except MCPDenied as exc:
        write_audit(
            connection=connection,
            tool_name=tool_name,
            operation='denied',
            result='denied',
            error=exc.message,
            client_label=label,
        )
        return {'ok': False, 'error': exc.message}
    except MCPError as exc:
        write_audit(
            connection=connection,
            tool_name=tool_name,
            operation='error',
            result='error',
            error=exc.message,
            client_label=label,
        )
        return {'ok': False, 'error': exc.message}
    except Exception:
        write_audit(
            connection=connection,
            tool_name=tool_name,
            operation='error',
            result='error',
            error='unexpected',
            client_label=label,
        )
        return {'ok': False, 'error': 'Не удалось выполнить операцию'}


async def _arun(tool_name, fn):
    # FastMCP вызывает tools из async-контекста; Django ORM только sync.
    return await sync_to_async(_run, thread_sensitive=True)(tool_name, fn)


def register_tools(mcp):
    @mcp.tool(name='products_list', description='Список товаров. Только поля, открытые подключению на чтение.')
    async def products_list(query: str = '', page: int = 1, page_size: int = 20, ordering: str = '-id', category_id: int = 0) -> dict:
        return await _arun('products_list', lambda connection, label: list_products(
            connection, query=query, page=page, page_size=page_size, ordering=ordering,
            category_id=category_id or None, client_label=label,
        ))

    @mcp.tool(name='products_get', description='Карточка товара по id. FAQ — список пар question / answer, если поле открыто.')
    async def products_get(product_id: int) -> dict:
        return await _arun('products_get', lambda connection, label: get_product(connection, product_id, client_label=label))

    @mcp.tool(name='products_search', description='Поиск товаров по названию и артикулу.')
    async def products_search(query: str, page: int = 1, page_size: int = 20) -> dict:
        return await _arun('products_search', lambda connection, label: list_products(
            connection, query=query, page=page, page_size=page_size, client_label=label, tool_name='products_search',
        ))

    @mcp.tool(name='products_update', description='Изменить один товар. Закрытые поля отклоняются целиком. Названия из таблицы: brand, manufacturer, category_slugs, subcategory_slugs, sub_subcategory_slug, tags. characteristics — объект «название: значение» или список. faq — список пар question / answer.')
    async def products_update(product_id: int, fields: dict) -> dict:
        return await _arun('products_update', lambda connection, label: update_product(
            connection, product_id, fields, client_label=label,
        ))

    @mcp.tool(name='products_faq_update', description='Пакетно записать FAQ. Каждый элемент: id, article и faq. Повторная отправка заменяет вопросы и не плодит дубли. Ошибка id/артикула касается только этого товара.')
    async def products_faq_update(items: list[dict]) -> dict:
        return await _arun('products_faq_update', lambda connection, label: update_product_faq_batch(
            connection, items, client_label=label,
        ))

    @mcp.tool(name='products_faq_export', description='Выгрузить FAQ для сверки: id, артикул, название, вопросы и предупреждения, если текст не сходится с дверью.')
    async def products_faq_export(query: str = '', ids: list[int] | None = None, articles: list[str] | None = None, page: int = 1, page_size: int = 50) -> dict:
        return await _arun('products_faq_export', lambda connection, label: export_product_faq(
            connection, query=query, ids=ids, articles=articles, page=page, page_size=page_size, client_label=label,
        ))

    @mcp.tool(name='products_prepare_update', description='Подготовить изменение одного или нескольких товаров. Применение: operations_apply.')
    async def products_prepare_update(items: list[dict]) -> dict:
        return await _arun('products_prepare_update', lambda connection, label: prepare_product_update(
            connection, items, client_label=label,
        ))

    @mcp.tool(name='products_create', description='Создать товар. Артикул задаётся один раз. Цена и остаток только если поле явно разрешено. Можно передать brand, manufacturer, category_slugs, subcategory_slugs, sub_subcategory_slug и tags названием, а characteristics объектом «название: значение».')
    async def products_create(fields: dict) -> dict:
        return await _arun('products_create', lambda connection, label: create_product(connection, fields, client_label=label))

    @mcp.tool(name='products_prepare_delete', description='Подготовить удаление товаров. Само удаление только через operations_apply.')
    async def products_prepare_delete(ids: list[int]) -> dict:
        return await _arun('products_prepare_delete', lambda connection, label: prepare_product_delete(
            connection, ids, client_label=label,
        ))

    @mcp.tool(name='products_characteristics_list', description='Список характеристик конкретного товара.')
    async def products_characteristics_list(product_id: int) -> dict:
        return await _arun('products_characteristics_list', lambda connection, label: list_product_characteristics(
            connection, product_id, client_label=label,
        ))

    @mcp.tool(
        name='products_characteristic_set',
        description='Создать или изменить значение характеристики у товара. Можно указать id вида/единицы или имя. create_missing=true создаст отсутствующие вид/единицу, если есть право characteristics.create.',
    )
    async def products_characteristic_set(
        product_id: int,
        value: str,
        characteristic_id: int = 0,
        characteristic_name: str = '',
        unit_id: int = 0,
        unit_name: str = '',
        position: int = 0,
        row_id: int = 0,
        create_missing: bool = False,
    ) -> dict:
        return await _arun('products_characteristic_set', lambda connection, label: set_product_characteristic(
            connection,
            product_id,
            value,
            characteristic_id=characteristic_id or None,
            characteristic_name=characteristic_name or None,
            unit_id=unit_id or None,
            unit_name=unit_name or None,
            position=position or None,
            row_id=row_id or None,
            create_missing=create_missing,
            client_label=label,
        ))

    @mcp.tool(name='products_characteristic_delete', description='Удалить значение характеристики у товара по row_id.')
    async def products_characteristic_delete(product_id: int, row_id: int) -> dict:
        return await _arun('products_characteristic_delete', lambda connection, label: delete_product_characteristic(
            connection, product_id, row_id, client_label=label,
        ))

    @mcp.tool(name='characteristics_kinds_list', description='Справочник видов характеристик.')
    async def characteristics_kinds_list(query: str = '', page: int = 1, page_size: int = 20) -> dict:
        return await _arun('characteristics_kinds_list', lambda connection, label: list_kinds(
            connection, query=query, page=page, page_size=page_size, client_label=label,
        ))

    @mcp.tool(name='characteristics_kinds_create', description='Создать вид характеристики. fields: name, param_type, position, show_in_compare, compare_direction, group_id, unit_ids.')
    async def characteristics_kinds_create(fields: dict) -> dict:
        return await _arun('characteristics_kinds_create', lambda connection, label: create_kind(
            connection, fields, client_label=label,
        ))

    @mcp.tool(name='characteristics_kinds_update', description='Изменить вид характеристики.')
    async def characteristics_kinds_update(kind_id: int, fields: dict) -> dict:
        return await _arun('characteristics_kinds_update', lambda connection, label: update_kind(
            connection, kind_id, fields, client_label=label,
        ))

    @mcp.tool(name='characteristics_kinds_prepare_delete', description='Подготовить удаление видов. Применение: operations_apply.')
    async def characteristics_kinds_prepare_delete(ids: list[int]) -> dict:
        return await _arun('characteristics_kinds_prepare_delete', lambda connection, label: prepare_kind_delete(
            connection, ids, client_label=label,
        ))

    @mcp.tool(name='characteristics_units_list', description='Справочник единиц измерения характеристик.')
    async def characteristics_units_list(query: str = '', page: int = 1, page_size: int = 20) -> dict:
        return await _arun('characteristics_units_list', lambda connection, label: list_units(
            connection, query=query, page=page, page_size=page_size, client_label=label,
        ))

    @mcp.tool(name='characteristics_units_create', description='Создать единицу. fields: name, parameter_ids.')
    async def characteristics_units_create(fields: dict) -> dict:
        return await _arun('characteristics_units_create', lambda connection, label: create_unit(
            connection, fields, client_label=label,
        ))

    @mcp.tool(name='characteristics_units_update', description='Изменить единицу.')
    async def characteristics_units_update(unit_id: int, fields: dict) -> dict:
        return await _arun('characteristics_units_update', lambda connection, label: update_unit(
            connection, unit_id, fields, client_label=label,
        ))

    @mcp.tool(name='characteristics_units_prepare_delete', description='Подготовить удаление единиц. Применение: operations_apply.')
    async def characteristics_units_prepare_delete(ids: list[int]) -> dict:
        return await _arun('characteristics_units_prepare_delete', lambda connection, label: prepare_unit_delete(
            connection, ids, client_label=label,
        ))

    @mcp.tool(name='categories_list', description='Список категорий. level: category, subcategory, subsubcategory.')
    async def categories_list(level: str = 'category', query: str = '', page: int = 1, page_size: int = 20) -> dict:
        return await _arun('categories_list', lambda connection, label: list_categories(
            connection, level=level, query=query, page=page, page_size=page_size, client_label=label,
        ))

    @mcp.tool(name='categories_get', description='Категория по уровню и id.')
    async def categories_get(level: str, category_id: int) -> dict:
        return await _arun('categories_get', lambda connection, label: get_category(
            connection, level, category_id, client_label=label,
        ))

    @mcp.tool(name='categories_create', description='Создать категорию. Для нижних уровней нужен parent_id.')
    async def categories_create(level: str, fields: dict) -> dict:
        return await _arun('categories_create', lambda connection, label: create_category(
            connection, level, fields, client_label=label,
        ))

    @mcp.tool(name='categories_update', description='Изменить поля категории выбранного уровня.')
    async def categories_update(level: str, category_id: int, fields: dict) -> dict:
        return await _arun('categories_update', lambda connection, label: update_category(
            connection, level, category_id, fields, client_label=label,
        ))

    @mcp.tool(name='categories_prepare_delete', description='Подготовить удаление категорий. Применение: operations_apply.')
    async def categories_prepare_delete(level: str, ids: list[int]) -> dict:
        return await _arun('categories_prepare_delete', lambda connection, label: prepare_category_delete(
            connection, level, ids, client_label=label,
        ))

    @mcp.tool(name='articles_list', description='Список статей блога.')
    async def articles_list(query: str = '', page: int = 1, page_size: int = 20) -> dict:
        return await _arun('articles_list', lambda connection, label: list_articles(
            connection, query=query, page=page, page_size=page_size, client_label=label,
        ))

    @mcp.tool(name='articles_get', description='Статья блога по id.')
    async def articles_get(article_id: int) -> dict:
        return await _arun('articles_get', lambda connection, label: get_article(connection, article_id, client_label=label))

    @mcp.tool(name='articles_search', description='Поиск статей по заголовку.')
    async def articles_search(query: str, page: int = 1, page_size: int = 20) -> dict:
        return await _arun('articles_search', lambda connection, label: list_articles(
            connection, query=query, page=page, page_size=page_size, client_label=label, tool_name='articles_search',
        ))

    @mcp.tool(name='articles_create', description='Создать статью блога.')
    async def articles_create(fields: dict) -> dict:
        return await _arun('articles_create', lambda connection, label: create_article(connection, fields, client_label=label))

    @mcp.tool(name='articles_update', description='Изменить разрешённые поля статьи.')
    async def articles_update(article_id: int, fields: dict) -> dict:
        return await _arun('articles_update', lambda connection, label: update_article(
            connection, article_id, fields, client_label=label,
        ))

    @mcp.tool(name='articles_publish', description='Показать или скрыть статью в навигации. Это публикация, отдельное право publish.')
    async def articles_publish(article_id: int, published: bool) -> dict:
        return await _arun('articles_publish', lambda connection, label: publish_article(
            connection, article_id, published, client_label=label,
        ))

    @mcp.tool(name='articles_prepare_delete', description='Подготовить удаление статей. Применение: operations_apply.')
    async def articles_prepare_delete(ids: list[int]) -> dict:
        return await _arun('articles_prepare_delete', lambda connection, label: prepare_article_delete(
            connection, ids, client_label=label,
        ))

    @mcp.tool(name='media_list', description='Файлы хранилища. kind: product_image, product_document, document, article_image.')
    async def media_list(kind: str = 'product_image', owner_id: int = 0, page: int = 1, page_size: int = 20) -> dict:
        return await _arun('media_list', lambda connection, label: list_media(
            connection, kind=kind, owner_id=owner_id or None, page=page, page_size=page_size, client_label=label,
        ))

    @mcp.tool(name='media_get', description='Один файл по виду и id.')
    async def media_get(kind: str, media_id: int) -> dict:
        return await _arun('media_get', lambda connection, label: get_media(connection, kind, media_id, client_label=label))

    @mcp.tool(name='media_upload', description='Загрузить файл в существующее хранилище. content_base64: содержимое, не больше 5 МБ.')
    async def media_upload(kind: str, owner_id: int, filename: str, content_base64: str, name: str = '') -> dict:
        return await _arun('media_upload', lambda connection, label: upload_media(
            connection, kind, owner_id, filename, content_base64, name=name, client_label=label,
        ))

    @mcp.tool(name='media_prepare_delete', description='Подготовить удаление файлов. Применение: operations_apply.')
    async def media_prepare_delete(kind: str, ids: list[int]) -> dict:
        return await _arun('media_prepare_delete', lambda connection, label: prepare_media_delete(
            connection, kind, ids, client_label=label,
        ))

    @mcp.tool(name='operations_get', description='Посмотреть свою подготовленную операцию.')
    async def operations_get(operation_id: int) -> dict:
        return await _arun('operations_get', lambda connection, label: get_operation(connection, operation_id, client_label=label))

    @mcp.tool(name='operations_apply', description='Один раз применить подготовленную операцию. Права проверяются снова.')
    async def operations_apply(operation_id: int) -> dict:
        return await _arun('operations_apply', lambda connection, label: apply_operation(connection, operation_id, client_label=label))

    @mcp.tool(name='operations_cancel', description='Отменить свою подготовленную операцию.')
    async def operations_cancel(operation_id: int) -> dict:
        return await _arun('operations_cancel', lambda connection, label: cancel_operation(connection, operation_id, client_label=label))
