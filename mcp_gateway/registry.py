"""Code registry of MCP entities, fields and tools.

The Nuxt matrix is rendered from this catalog. Adding an entity here
exposes it in the admin UI without a frontend change. Tools for entities
marked implemented=False are not registered on the gateway.
"""

ACTIONS = ('read', 'create', 'update', 'delete', 'publish')

CONTENT_TEXT_FIELDS = (
    'name',
    'description',
    'content',
    'seo_title',
    'seo_description',
    'seo_keywords',
    'seo_tags',
    'alt_image',
    'title_image',
)

PRODUCT_SENSITIVE_FIELDS = (
    'price',
    'discount',
    'price_m2',
    'price_m3',
    'price_kg',
    'price_li',
    'product_count',
    'article',
    'slug',
    'price_on_request',
)

SEO_FIELDS = (
    'seo_title',
    'seo_description',
    'seo_keywords',
    'seo_tags',
    'alt_image',
    'title_image',
    'meta_robots',
)

CATEGORY_WRITE_FIELDS = (
    'name',
    'description',
    'slug',
    'position',
    'in_navigation',
    'parent_id',
) + SEO_FIELDS

ARTICLE_WRITE_FIELDS = (
    'title',
    'content',
    'slug',
    'position',
    'in_navigation',
    'article_category_id',
    'article_subcategory_id',
) + SEO_FIELDS

ENTITIES = {
    'products': {
        'title': 'Товары',
        'implemented': True,
        'actions': ['read', 'create', 'update', 'delete'],
        'read_fields': [
            'id', 'name', 'article', 'slug', 'description', 'content', 'faq',
            'price', 'discount', 'price_m2', 'price_m3', 'price_kg', 'price_li',
            'product_count', 'price_on_request', 'hit', 'sale', 'type',
            'category_ids', 'subcategory_ids', 'sub_subcategory_id',
            'brand_id', 'manufacturer_id', 'tag_ids', 'characteristics',
            *SEO_FIELDS,
        ],
        'write_fields': [
            *CONTENT_TEXT_FIELDS,
            *PRODUCT_SENSITIVE_FIELDS,
            'hit', 'sale', 'type', 'meta_robots', 'faq',
            'category_ids', 'subcategory_ids', 'sub_subcategory_id',
            'brand_id', 'manufacturer_id', 'tag_ids', 'characteristics',
        ],
        'create_identity_fields': ['article', 'slug'],
        'sensitive_fields': list(PRODUCT_SENSITIVE_FIELDS),
        'content_update_fields': [*CONTENT_TEXT_FIELDS, 'characteristics', 'faq'],
        'write_requires_field_allow': True,
    },
    'characteristics': {
        'title': 'Характеристики',
        'implemented': True,
        'actions': ['read', 'create', 'update', 'delete'],
        'read_fields': [
            'id', 'name', 'param_type', 'position', 'show_in_compare',
            'compare_direction', 'group_id', 'parameter_ids', 'kind',
        ],
        'write_fields': [
            'name', 'param_type', 'position', 'show_in_compare',
            'compare_direction', 'group_id', 'parameter_ids',
        ],
        'create_identity_fields': ['name'],
        'sensitive_fields': [],
        'content_update_fields': ['name', 'param_type', 'position', 'show_in_compare', 'compare_direction', 'group_id', 'parameter_ids'],
        'write_requires_field_allow': True,
        'kinds': ['kind', 'unit'],
    },
    'categories': {
        'title': 'Категории',
        'implemented': True,
        'actions': ['read', 'create', 'update', 'delete'],
        'read_fields': [
            'id', 'level', 'name', 'description', 'slug', 'position',
            'in_navigation', 'parent_id', *SEO_FIELDS,
        ],
        'write_fields': list(CATEGORY_WRITE_FIELDS),
        'create_identity_fields': ['slug'],
        'sensitive_fields': ['slug'],
        'content_update_fields': ['name', 'description', *SEO_FIELDS],
        'levels': ['category', 'subcategory', 'subsubcategory'],
        'write_requires_field_allow': True,
    },
    'articles': {
        'title': 'Блог',
        'implemented': True,
        'actions': ['read', 'create', 'update', 'delete', 'publish'],
        'read_fields': [
            'id', 'title', 'content', 'slug', 'position', 'in_navigation',
            'article_category_id', 'article_subcategory_id', 'created_at',
            *SEO_FIELDS,
        ],
        'write_fields': list(ARTICLE_WRITE_FIELDS),
        'create_identity_fields': ['slug'],
        'sensitive_fields': ['slug'],
        'content_update_fields': [
            'title', 'content', *SEO_FIELDS,
        ],
        'publish_field': 'in_navigation',
        'write_requires_field_allow': True,
    },
    'media': {
        'title': 'Медиа',
        'implemented': True,
        'actions': ['read', 'create', 'update', 'delete'],
        'read_fields': ['id', 'kind', 'name', 'owner_id', 'url'],
        'write_fields': ['name', 'kind', 'owner_id'],
        'create_identity_fields': [],
        'sensitive_fields': [],
        'content_update_fields': ['name'],
        'kinds': ['product_image', 'product_document', 'document', 'article_image'],
        'write_requires_field_allow': False,
    },
    'orders': {
        'title': 'Заказы',
        'implemented': False,
        'actions': ['read'],
        'read_fields': ['id', 'status'],
        'write_fields': [],
        'create_identity_fields': [],
        'sensitive_fields': [],
        'content_update_fields': [],
    },
    'booths': {
        'title': 'Бытовки',
        'implemented': False,
        'actions': ['read', 'update'],
        'read_fields': ['id', 'name'],
        'write_fields': ['name', 'description'],
        'create_identity_fields': [],
        'sensitive_fields': ['price', 'article'],
        'content_update_fields': ['name', 'description'],
    },
    'promotions': {
        'title': 'Акции',
        'implemented': False,
        'actions': ['read', 'update'],
        'read_fields': ['id', 'title'],
        'write_fields': ['title', 'description'],
        'create_identity_fields': [],
        'sensitive_fields': [],
        'content_update_fields': ['title', 'description'],
    },
    'reviews': {
        'title': 'Отзывы',
        'implemented': False,
        'actions': ['read', 'publish'],
        'read_fields': ['id', 'text', 'is_published'],
        'write_fields': [],
        'create_identity_fields': [],
        'sensitive_fields': [],
        'content_update_fields': [],
    },
    'pages': {
        'title': 'Страницы CMS',
        'implemented': False,
        'actions': ['read', 'update'],
        'read_fields': ['id'],
        'write_fields': ['content'],
        'create_identity_fields': [],
        'sensitive_fields': [],
        'content_update_fields': ['content'],
    },
}

# tool name -> required (entity, action). Checked on every call.
TOOLS = [
    {'name': 'products_list', 'title': 'Список товаров', 'category': 'products', 'entity': 'products', 'action': 'read', 'description': 'Список товаров с пагинацией и фильтром по полям чтения.'},
    {'name': 'products_get', 'title': 'Карточка товара', 'category': 'products', 'entity': 'products', 'action': 'read', 'description': 'Товар по id. FAQ возвращается списком question / answer, если поле открыто.'},
    {'name': 'products_search', 'title': 'Поиск товаров', 'category': 'products', 'entity': 'products', 'action': 'read', 'description': 'Поиск по названию и артикулу.'},
    {'name': 'products_update', 'title': 'Изменение товара', 'category': 'products', 'entity': 'products', 'action': 'update', 'description': 'Изменение одного товара. Бренд, производитель, категории, теги и характеристики принимаются так же, как в загрузочной таблице. faq — список пар question / answer, повторная запись не создаёт дубли.'},
    {'name': 'products_faq_update', 'title': 'Пакетная запись FAQ', 'category': 'products', 'entity': 'products', 'action': 'update', 'description': 'Записать FAQ по списку товаров. Каждый элемент: id, article и faq. Несовпадение id и артикула даёт ошибку только по этому товару.'},
    {'name': 'products_faq_export', 'title': 'Выгрузка FAQ', 'category': 'products', 'entity': 'products', 'action': 'read', 'description': 'Выгрузить FAQ товаров для сверки: id, артикул, название, вопросы и предупреждения о несоответствии двери.'},
    {'name': 'products_prepare_update', 'title': 'Подготовка изменения товаров', 'category': 'products', 'entity': 'products', 'action': 'update', 'description': 'Предпросмотр изменения одного или нескольких товаров.'},
    {'name': 'products_create', 'title': 'Создание товара', 'category': 'products', 'entity': 'products', 'action': 'create', 'description': 'Создание товара. Бренд, производитель, категории и теги можно передать названием. Характеристики — объектом в том же запросе.'},
    {'name': 'products_prepare_delete', 'title': 'Подготовка удаления товаров', 'category': 'products', 'entity': 'products', 'action': 'delete', 'description': 'Удаление только после подтверждения.'},
    {'name': 'products_characteristics_list', 'title': 'Характеристики товара', 'category': 'products', 'entity': 'products', 'action': 'read', 'description': 'Значения характеристик конкретного товара.'},
    {'name': 'products_characteristic_set', 'title': 'Запись характеристики товара', 'category': 'products', 'entity': 'products', 'action': 'update', 'description': 'Создать или изменить значение характеристики у товара.'},
    {'name': 'products_characteristic_delete', 'title': 'Удаление характеристики товара', 'category': 'products', 'entity': 'products', 'action': 'update', 'description': 'Удалить значение характеристики у товара.'},
    {'name': 'characteristics_kinds_list', 'title': 'Список видов характеристик', 'category': 'characteristics', 'entity': 'characteristics', 'action': 'read', 'description': 'Справочник названий характеристик.'},
    {'name': 'characteristics_kinds_create', 'title': 'Создание вида характеристики', 'category': 'characteristics', 'entity': 'characteristics', 'action': 'create', 'description': 'Новое название характеристики в справочнике.'},
    {'name': 'characteristics_kinds_update', 'title': 'Изменение вида характеристики', 'category': 'characteristics', 'entity': 'characteristics', 'action': 'update', 'description': 'Переименовать или изменить параметры вида.'},
    {'name': 'characteristics_kinds_prepare_delete', 'title': 'Подготовка удаления вида', 'category': 'characteristics', 'entity': 'characteristics', 'action': 'delete', 'description': 'Удаление вида только после подтверждения. Затронет значения товаров.'},
    {'name': 'characteristics_units_list', 'title': 'Список единиц характеристик', 'category': 'characteristics', 'entity': 'characteristics', 'action': 'read', 'description': 'Справочник единиц измерения характеристик.'},
    {'name': 'characteristics_units_create', 'title': 'Создание единицы', 'category': 'characteristics', 'entity': 'characteristics', 'action': 'create', 'description': 'Новая единица измерения, опционально с привязкой к видам.'},
    {'name': 'characteristics_units_update', 'title': 'Изменение единицы', 'category': 'characteristics', 'entity': 'characteristics', 'action': 'update', 'description': 'Переименовать единицу или сменить привязку к видам.'},
    {'name': 'characteristics_units_prepare_delete', 'title': 'Подготовка удаления единицы', 'category': 'characteristics', 'entity': 'characteristics', 'action': 'delete', 'description': 'Удаление единицы только после подтверждения.'},
    {'name': 'categories_list', 'title': 'Список категорий', 'category': 'categories', 'entity': 'categories', 'action': 'read', 'description': 'Категории выбранного уровня.'},
    {'name': 'categories_get', 'title': 'Карточка категории', 'category': 'categories', 'entity': 'categories', 'action': 'read', 'description': 'Категория по уровню и id.'},
    {'name': 'categories_create', 'title': 'Создание категории', 'category': 'categories', 'entity': 'categories', 'action': 'create', 'description': 'Создание категории, подкатегории или третьего уровня.'},
    {'name': 'categories_update', 'title': 'Изменение категории', 'category': 'categories', 'entity': 'categories', 'action': 'update', 'description': 'Изменение текстовых и SEO-полей категории.'},
    {'name': 'categories_prepare_delete', 'title': 'Подготовка удаления категории', 'category': 'categories', 'entity': 'categories', 'action': 'delete', 'description': 'Удаление категории только после подтверждения.'},
    {'name': 'articles_list', 'title': 'Список статей', 'category': 'articles', 'entity': 'articles', 'action': 'read', 'description': 'Список статей блога.'},
    {'name': 'articles_get', 'title': 'Карточка статьи', 'category': 'articles', 'entity': 'articles', 'action': 'read', 'description': 'Статья по id.'},
    {'name': 'articles_search', 'title': 'Поиск статей', 'category': 'articles', 'entity': 'articles', 'action': 'read', 'description': 'Поиск по заголовку.'},
    {'name': 'articles_create', 'title': 'Создание статьи', 'category': 'articles', 'entity': 'articles', 'action': 'create', 'description': 'Создание статьи блога.'},
    {'name': 'articles_update', 'title': 'Изменение статьи', 'category': 'articles', 'entity': 'articles', 'action': 'update', 'description': 'Изменение разрешённых полей статьи.'},
    {'name': 'articles_publish', 'title': 'Публикация статьи', 'category': 'articles', 'entity': 'articles', 'action': 'publish', 'description': 'Включение или выключение показа в навигации.'},
    {'name': 'articles_prepare_delete', 'title': 'Подготовка удаления статьи', 'category': 'articles', 'entity': 'articles', 'action': 'delete', 'description': 'Удаление статьи только после подтверждения.'},
    {'name': 'media_list', 'title': 'Список медиа', 'category': 'media', 'entity': 'media', 'action': 'read', 'description': 'Файлы существующего хранилища.'},
    {'name': 'media_get', 'title': 'Карточка медиа', 'category': 'media', 'entity': 'media', 'action': 'read', 'description': 'Файл по виду и id.'},
    {'name': 'media_upload', 'title': 'Загрузка медиа', 'category': 'media', 'entity': 'media', 'action': 'create', 'description': 'Загрузка в существующие ImageField и FileField.'},
    {'name': 'media_prepare_delete', 'title': 'Подготовка удаления медиа', 'category': 'media', 'entity': 'media', 'action': 'delete', 'description': 'Удаление файла только после подтверждения.'},
    {'name': 'operations_get', 'title': 'Просмотр подготовленной операции', 'category': 'operations', 'entity': None, 'action': None, 'description': 'Предпросмотр своей ожидающей операции.'},
    {'name': 'operations_apply', 'title': 'Подтверждение операции', 'category': 'operations', 'entity': None, 'action': None, 'description': 'Одноразовое применение подготовленных изменений.'},
    {'name': 'operations_cancel', 'title': 'Отмена операции', 'category': 'operations', 'entity': None, 'action': None, 'description': 'Отмена своей ожидающей операции.'},
]


def catalog_payload():
    entities = []
    for code, spec in ENTITIES.items():
        entities.append({
            'code': code,
            'title': spec['title'],
            'implemented': spec['implemented'],
            'actions': spec['actions'],
            'read_fields': spec['read_fields'],
            'write_fields': spec['write_fields'],
            'create_identity_fields': spec.get('create_identity_fields') or [],
            'sensitive_fields': spec['sensitive_fields'],
            'content_update_fields': spec['content_update_fields'],
            'levels': spec.get('levels', []),
            'kinds': spec.get('kinds', []),
            'publish_field': spec.get('publish_field'),
        })
    return {
        'actions': [
            {'code': 'read', 'title': 'Просмотр'},
            {'code': 'create', 'title': 'Создание'},
            {'code': 'update', 'title': 'Изменение'},
            {'code': 'delete', 'title': 'Удаление'},
            {'code': 'publish', 'title': 'Публикация'},
        ],
        'entities': entities,
        'tools': TOOLS,
    }


def entity_spec(code):
    spec = ENTITIES.get(code)
    if spec is None:
        raise KeyError(code)
    return spec


def tool_spec(name):
    for tool in TOOLS:
        if tool['name'] == name:
            return tool
    return None
