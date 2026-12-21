import csv
import io
import re
from datetime import datetime, date

from django.db import transaction
from django.utils.text import slugify

from .models import (
    Brand,
    Category,
    DynamicParameter,
    Manufacturer,
    Product,
    ProductDynamicParameterValue,
    ProductPrices,
    Subcategory,
    Subsubcategory,
    Tag,
)

CSV_DELIMITER = ';'

CSV_COLUMNS = [
    'id',
    'article',
    'name',
    'slug',
    'price',
    'price_m2',
    'price_m3',
    'price_kg',
    'discount',
    'price_on_request',
    'hit',
    'sale',
    'product_count',
    'type',
    'brand',
    'manufacturer',
    'category_slugs',
    'subcategory_slugs',
    'sub_subcategory_slug',
    'tags',
    'seo_title',
    'seo_description',
    'seo_keywords',
    'seo_tags',
    'alt_image',
    'title_image',
    'meta_robots',
]

FIELD_ALIAS_GROUPS = {
    'id': ['id'],
    'article': ['артикул для 1с', 'артикул', 'article', 'код товара'],
    'name': [
        'наименование товара для сайта и для 1с',
        'наименование товара для сайта',
        'название',
        'name',
        'наименование товара для 1с',
        'наименование для 1с',
        'наименование товара по прайсу',
    ],
    'slug': ['slug'],
    'price': [
        'цена на сайте',
        'цена за лист, руб',
        'цена за лист',
        'цена безнал новая с ндс',
        'цена',
        'price',
    ],
    'price_m3': ['цена за м3 безнал, руб', 'цена за м3', 'price_m3'],
    'price_m2': ['цена за м2', 'price_m2'],
    'price_kg': ['цена за кг', 'price_kg'],
    'discount': ['скидка', 'discount'],
    'price_on_request': ['цена_по_запросу', 'price_on_request'],
    'hit': ['хит', 'hit'],
    'sale': ['акция', 'sale'],
    'product_count': ['количество', 'product_count'],
    'type': ['тип продукта', 'type'],
    'unit': [
        'ед. изм',
        'ед изм',
        'единица товара',
        'единица измерения товара',
    ],
    'brand': ['бренд', 'brand', 'торговая марка'],
    'manufacturer': ['производитель', 'manufacturer'],
    'category_slugs': ['категория', 'категории', 'category_slugs'],
    'subcategory_slugs': ['подкатегория', 'подкатегории', 'subcategory_slugs'],
    'sub_subcategory_slug': [
        'категория третьего уровня',
        'sub_subcategory_slug',
        'категория_3',
    ],
    'tags': ['теги', 'tags'],
    'seo_title': ['seo_title'],
    'seo_description': ['seo_description'],
    'seo_keywords': ['seo_keywords'],
    'seo_tags': ['seo_tags'],
    'alt_image': ['alt_image'],
    'title_image': ['title_image'],
    'meta_robots': ['meta_robots'],
    'description': ['описание общее', 'описание', 'description'],
}

SKIP_HEADER_KEYS = {
    '',
    '№',
    'no',
    'n',
    '#',
    'номер',
    'номер продукта',
    'номер на сайте',
    'добавить',
    'в документах от производителя',
    'код продукта поставщика',
    'норма загрузки в машину, уп',
    'норма паллетной загрузки, уп',
}

TRUE_VALUES = {'1', 'true', 'yes', 'да', 'y', 't'}
FALSE_VALUES = {'0', 'false', 'no', 'нет', 'n', 'f'}
ALLOWED_TYPES = {choice[0] for choice in Product.PRODUCT_TYPE}

_CYRILLIC = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'h', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}

HEADER_ALIASES = {
    'id': 'id',
    'артикул': 'article',
    'article': 'article',
    'название': 'name',
    'name': 'name',
    'slug': 'slug',
    'цена': 'price',
    'price': 'price',
    'цена за м2': 'price_m2',
    'price_m2': 'price_m2',
    'цена за м3': 'price_m3',
    'price_m3': 'price_m3',
    'цена за кг': 'price_kg',
    'price_kg': 'price_kg',
    'скидка': 'discount',
    'discount': 'discount',
    'цена_по_запросу': 'price_on_request',
    'price_on_request': 'price_on_request',
    'хит': 'hit',
    'hit': 'hit',
    'акция': 'sale',
    'sale': 'sale',
    'количество': 'product_count',
    'product_count': 'product_count',
    'тип': 'type',
    'type': 'type',
    'бренд': 'brand',
    'brand': 'brand',
    'производитель': 'manufacturer',
    'manufacturer': 'manufacturer',
    'категории': 'category_slugs',
    'category_slugs': 'category_slugs',
    'подкатегории': 'subcategory_slugs',
    'subcategory_slugs': 'subcategory_slugs',
    'категория_3': 'sub_subcategory_slug',
    'sub_subcategory_slug': 'sub_subcategory_slug',
    'теги': 'tags',
    'tags': 'tags',
    'seo_title': 'seo_title',
    'seo_description': 'seo_description',
    'seo_keywords': 'seo_keywords',
    'seo_tags': 'seo_tags',
    'alt_image': 'alt_image',
    'title_image': 'title_image',
    'meta_robots': 'meta_robots',
}


def _cell(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d')
    if isinstance(value, date):
        return value.strftime('%Y-%m-%d')
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        text = format(value, 'f').rstrip('0').rstrip('.')
        return text
    if isinstance(value, int):
        return str(value)
    return str(value).replace('\xa0', ' ').strip()


def _split_list(value):
    raw = _cell(value)
    if not raw:
        return []
    return [part.strip() for part in re.split(r'[;|,]', raw) if part.strip()]


def _join_list(values):
    return ';'.join(str(item) for item in values if item)


def _parse_bool(value, default=None):
    raw = _cell(value).lower()
    if not raw:
        return default
    if raw in TRUE_VALUES:
        return True
    if raw in FALSE_VALUES:
        return False
    return default


def _parse_int(value, default=0):
    raw = _cell(value).replace(' ', '').replace(',', '.')
    raw = re.sub(r'[^\d.\-]', '', raw)
    if not raw:
        return default
    try:
        return int(round(float(raw)))
    except (TypeError, ValueError):
        raise ValueError(f'Некорректное число: {value}')


def _detect_delimiter(sample):
    if sample.count(';') >= sample.count(','):
        return ';'
    return ','


def _norm_header_key(value):
    text = _cell(value).lower().replace('ё', 'е')
    text = text.replace('|', ' ')
    text = re.sub(r'[\r\n\t]+', ' ', text)
    text = re.sub(r'[«»"“”]+', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text.rstrip(' .:')


def _display_header(value):
    text = _cell(value).replace('|', ' ')
    text = re.sub(r'[\r\n\t]+', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip(' .:')
    return text[:100]


def _slug_from(value, fallback='item'):
    text = _cell(value).lower()
    translit = ''.join(_CYRILLIC.get(char, char) for char in text)
    slug = slugify(translit) or slugify(_cell(fallback)) or 'item'
    return slug or 'item'


def _unique_value(field_name, value, exclude_id=None, max_length=200, model=None):
    model = model or Product
    base = (_cell(value) or 'item')[:max_length]
    qs = model.objects.filter(**{field_name: base})
    if exclude_id:
        qs = qs.exclude(pk=exclude_id)
    if not qs.exists():
        return base
    index = 1
    while True:
        suffix = f'-{index}'
        candidate = f'{base[:max_length - len(suffix)]}{suffix}'
        check = model.objects.filter(**{field_name: candidate})
        if exclude_id:
            check = check.exclude(pk=exclude_id)
        if not check.exists():
            return candidate
        index += 1


def _unique_slug(model, value, exclude_id=None, max_length=200):
    return _unique_value('slug', value, exclude_id=exclude_id, max_length=max_length, model=model)


def _find_named(model, value):
    raw = _cell(value)
    if not raw:
        return None
    return model.objects.filter(slug=raw).first() or model.objects.filter(name=raw).first()


def _classify_header(header):
    key = _norm_header_key(header)
    if key in SKIP_HEADER_KEYS:
        return ('skip', None, None)
    best = None
    for field, aliases in FIELD_ALIAS_GROUPS.items():
        for rank, alias in enumerate(aliases):
            if key == alias and (best is None or rank < best[2]):
                best = ('field', field, rank)
    if best:
        return best
    if key.startswith('цена за м3'):
        return ('field', 'price_m3', 20)
    if key.startswith('цена за м2'):
        return ('field', 'price_m2', 20)
    if key.startswith('цена за кг'):
        return ('field', 'price_kg', 20)
    if key.startswith('цена за лист') or key.startswith('цена за шт'):
        return ('field', 'price', 20)
    if 'цена безнал' in key:
        return ('field', 'price', 30)
    if not key:
        return ('skip', None, None)
    return ('char', None, None)


def _header_score(values):
    score = 0
    has_name = False
    has_article = False
    for value in values:
        kind, field, _rank = _classify_header(value)
        if kind != 'field':
            continue
        score += 1
        if field == 'name':
            has_name = True
        if field == 'article':
            has_article = True
    return score, has_name, has_article


def _is_header_row(values):
    score, has_name, has_article = _header_score(values)
    return score >= 3 and (has_name or has_article)


def product_to_row(product):
    return {
        'id': product.id,
        'article': product.article or '',
        'name': product.name or '',
        'slug': product.slug or '',
        'price': product.price or 0,
        'price_m2': product.price_m2 or 0,
        'price_m3': product.price_m3 or 0,
        'price_kg': product.price_kg or 0,
        'discount': product.discount or 0,
        'price_on_request': 'true' if product.price_on_request else 'false',
        'hit': 'true' if product.hit else 'false',
        'sale': 'true' if product.sale else 'false',
        'product_count': product.product_count or 0,
        'type': product.type or '',
        'brand': product.brand.slug if product.brand else '',
        'manufacturer': product.manufacturer.slug if product.manufacturer else '',
        'category_slugs': _join_list(product.category.values_list('slug', flat=True)),
        'subcategory_slugs': _join_list(product.subcategory.values_list('slug', flat=True)),
        'sub_subcategory_slug': product.sub_subcategory.slug if product.sub_subcategory else '',
        'tags': _join_list(product.tags.values_list('name', flat=True)),
        'seo_title': product.seo_title or '',
        'seo_description': product.seo_description or '',
        'seo_keywords': product.seo_keywords or '',
        'seo_tags': product.seo_tags or '',
        'alt_image': product.alt_image or '',
        'title_image': product.title_image or '',
        'meta_robots': 'true' if product.meta_robots else 'false',
    }


def build_csv(rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=CSV_COLUMNS,
        delimiter=CSV_DELIMITER,
        extrasaction='ignore',
        lineterminator='\n',
    )
    writer.writeheader()
    for row in rows:
        writer.writerow({key: _cell(row.get(key)) for key in CSV_COLUMNS})
    return buffer.getvalue().encode('utf-8-sig')


def export_products_csv(queryset):
    products = (
        queryset.select_related('brand', 'manufacturer', 'sub_subcategory')
        .prefetch_related('category', 'subcategory', 'tags')
        .order_by('id')
    )
    return build_csv(product_to_row(product) for product in products)


def csv_template_bytes():
    return build_csv([{key: '' for key in CSV_COLUMNS}])


def _map_values(headers, values):
    fields = {}
    ranks = {}
    characteristics = []
    seen_chars = {}
    for header, value in zip(headers, values):
        kind, field, rank = _classify_header(header)
        cell = _cell(value)
        if kind == 'skip':
            continue
        if kind == 'field':
            current = fields.get(field, '')
            current_rank = ranks.get(field, 10_000)
            if cell and (not current or rank < current_rank):
                fields[field] = cell
                ranks[field] = rank
            elif field not in fields:
                fields[field] = ''
                ranks[field] = rank
            continue
        if not cell:
            continue
        name = _display_header(header)
        if not name:
            continue
        if name not in seen_chars:
            seen_chars[name] = len(characteristics)
            characteristics.append((name, cell[:200]))
        else:
            characteristics[seen_chars[name]] = (name, cell[:200])
    return fields, characteristics


def _is_section_row(fields, values, characteristics):
    name = _cell(fields.get('name'))
    article = _cell(fields.get('article'))
    if article:
        return False
    filled = [item for item in values if _cell(item)]
    if not name and not article:
        return True
    if name and len(filled) <= 2 and not _cell(fields.get('brand')) and not characteristics:
        return True
    numeric_only = filled and all(re.fullmatch(r'\d{1,3}', _cell(item)) for item in filled)
    if numeric_only:
        return True
    return False


def _parse_product_type(value):
    raw = _cell(value)
    if not raw:
        return None
    upper = raw.upper()
    if upper in ALLOWED_TYPES:
        return upper
    low = raw.lower()
    if 'рулон' in low:
        return Product.RN
    if 'лист' in low:
        return Product.LT
    if 'палл' in low:
        return Product.PA
    if 'поддон' in low:
        return Product.PL
    if 'баллон' in low:
        return Product.BL
    if 'упак' in low:
        return Product.BO
    if 'штук' in low or low in {'шт', 'шт.'}:
        return Product.PI
    return None


class _CatalogCache:
    def __init__(self):
        self.brands = {}
        self.manufacturers = {}
        self.categories = {}
        self.subcategories = {}
        self.subsubs = {}
        self.tags = {}
        self.parameters = {}

    def _cached(self, store, key, factory):
        if key not in store:
            store[key] = factory()
        return store[key]

    def brand(self, value):
        raw = _cell(value)
        if not raw:
            return None
        return self._cached(self.brands, raw.lower(), lambda: self._get_or_create_named(Brand, raw))

    def manufacturer(self, value):
        raw = _cell(value)
        if not raw:
            return None
        return self._cached(self.manufacturers, raw.lower(), lambda: self._get_or_create_named(Manufacturer, raw))

    def category(self, value):
        raw = _cell(value)
        if not raw:
            return None
        return self._cached(self.categories, raw.lower(), lambda: self._get_or_create_named(Category, raw))

    def subcategory(self, value, parent=None):
        raw = _cell(value)
        if not raw:
            return None
        parent_id = parent.id if parent else None
        cache_key = f'{raw.lower()}::{parent_id}'
        return self._cached(self.subcategories, cache_key, lambda: self._get_or_create_subcategory(raw, parent))

    def subsubcategory(self, value, parent=None):
        raw = _cell(value)
        if not raw:
            return None
        parent_id = parent.id if parent else None
        cache_key = f'{raw.lower()}::{parent_id}'
        return self._cached(self.subsubs, cache_key, lambda: self._get_or_create_subsubcategory(raw, parent))

    def tag(self, value):
        raw = _cell(value)
        if not raw:
            return None
        return self._cached(self.tags, raw.lower(), lambda: Tag.objects.get_or_create(name=raw[:50])[0])

    def parameter(self, name):
        raw = _display_header(name)
        if not raw:
            return None
        return self._cached(self.parameters, raw.lower(), lambda: self._get_or_create_parameter(raw))

    def _get_or_create_named(self, model, value):
        obj = model.objects.filter(slug=value).first() or model.objects.filter(name__iexact=value).first()
        if obj:
            return obj
        obj = model(name=value, slug=_unique_slug(model, _slug_from(value)))
        obj.save()
        return obj

    def _get_or_create_subcategory(self, value, parent):
        qs = Subcategory.objects.filter(name__iexact=value)
        if parent:
            match = qs.filter(category=parent).first()
            if match:
                return match
        match = qs.first() or Subcategory.objects.filter(slug=value).first()
        if match:
            if parent and not match.category:
                match.category = parent
                match.save(update_fields=['category'])
            return match
        obj = Subcategory(
            name=value,
            category=parent,
            slug=_unique_slug(Subcategory, _slug_from(value)),
        )
        obj.save()
        return obj

    def _get_or_create_subsubcategory(self, value, parent):
        qs = Subsubcategory.objects.filter(name__iexact=value)
        if parent:
            match = qs.filter(subcategory=parent).first()
            if match:
                return match
        match = qs.first() or Subsubcategory.objects.filter(slug=value).first()
        if match:
            if parent and not match.subcategory:
                match.subcategory = parent
                match.save(update_fields=['subcategory'])
            return match
        obj = Subsubcategory(
            name=value,
            subcategory=parent,
            slug=_unique_slug(Subsubcategory, _slug_from(value)),
        )
        obj.save()
        return obj

    def _get_or_create_parameter(self, name):
        obj = DynamicParameter.objects.filter(name__iexact=name).first()
        if obj:
            return obj
        return DynamicParameter.objects.create(name=name[:100], param_type='text')


def _apply_product_fields(product, row, is_update, cache):
    name = _cell(row.get('name'))[:200]
    article = _cell(row.get('article'))[:200]
    slug = _cell(row.get('slug'))

    if name:
        product.name = name
    elif not is_update:
        raise ValueError('Не указано название')

    if article:
        if is_update and product.article != article and Product.objects.filter(article=article).exclude(pk=product.pk).exists():
            raise ValueError(f'Артикул уже занят: {article}')
        product.article = article
    elif not is_update:
        product.article = _unique_value('article', _slug_from(product.name) or 'item')

    if slug:
        if is_update and product.slug != slug and Product.objects.filter(slug=slug).exclude(pk=product.pk).exists():
            raise ValueError(f'Slug уже занят: {slug}')
        product.slug = slug if is_update else _unique_value('slug', slug)
    if not product.slug:
        product.slug = _unique_value(
            'slug',
            _slug_from(product.name, product.article or 'item'),
            exclude_id=product.pk,
        )

    if 'price' in row and _cell(row.get('price')) != '':
        product.price = _parse_int(row.get('price'), 0)
    if 'discount' in row and _cell(row.get('discount')) != '':
        product.discount = _parse_int(row.get('discount'), 0)
    if 'product_count' in row and _cell(row.get('product_count')) != '':
        product.product_count = _parse_int(row.get('product_count'), 1)
    if 'price_m2' in row and _cell(row.get('price_m2')) != '':
        product.price_m2 = _parse_int(row.get('price_m2'), 0)
    if 'price_m3' in row and _cell(row.get('price_m3')) != '':
        product.price_m3 = _parse_int(row.get('price_m3'), 0)
    if 'price_kg' in row and _cell(row.get('price_kg')) != '':
        product.price_kg = _parse_int(row.get('price_kg'), 0)

    parsed = _parse_bool(row.get('price_on_request'))
    if parsed is not None:
        product.price_on_request = parsed
    parsed = _parse_bool(row.get('hit'))
    if parsed is not None:
        product.hit = parsed
    parsed = _parse_bool(row.get('sale'))
    if parsed is not None:
        product.sale = parsed
    parsed = _parse_bool(row.get('meta_robots'))
    if parsed is not None:
        product.meta_robots = parsed

    product_type = _parse_product_type(row.get('type')) or _parse_product_type(row.get('unit'))
    if product_type:
        product.type = product_type

    for field in ('seo_title', 'seo_description', 'seo_keywords', 'seo_tags', 'alt_image', 'title_image', 'description'):
        if field in row and _cell(row.get(field)) != '':
            setattr(product, field, _cell(row.get(field)))

    brand_value = _cell(row.get('brand'))
    if brand_value:
        product.brand = cache.brand(brand_value)

    manufacturer_value = _cell(row.get('manufacturer'))
    if manufacturer_value:
        product.manufacturer = cache.manufacturer(manufacturer_value)


def _apply_relations(product, row, cache):
    category_names = _split_list(row.get('category_slugs'))
    categories = [cache.category(name) for name in category_names]
    categories = [item for item in categories if item]
    if categories:
        product.category.set(categories)

    subcategory_names = _split_list(row.get('subcategory_slugs'))
    parent_category = categories[0] if categories else None
    subcategories = [cache.subcategory(name, parent_category) for name in subcategory_names]
    subcategories = [item for item in subcategories if item]
    if subcategories:
        product.subcategory.set(subcategories)

    sub_sub_value = _cell(row.get('sub_subcategory_slug'))
    if sub_sub_value:
        parent_sub = subcategories[0] if subcategories else None
        product.sub_subcategory = cache.subsubcategory(sub_sub_value, parent_sub)
        product.save(update_fields=['sub_subcategory'])

    tag_names = _split_list(row.get('tags'))
    if tag_names:
        product.tags.set([cache.tag(name) for name in tag_names if name])

    extra_prices = {
        'м2': (row.get('price_m2'), 'price_m2'),
        'м3': (row.get('price_m3'), 'price_m3'),
        'кг': (row.get('price_kg'), 'price_kg'),
    }
    for name, (raw, _field) in extra_prices.items():
        if _cell(raw) == '':
            continue
        ProductPrices.objects.update_or_create(
            product=product,
            name=name,
            defaults={'price': _parse_int(raw, 0)},
        )


def _apply_characteristics(product, characteristics, cache):
    if not characteristics:
        return
    ProductDynamicParameterValue.objects.filter(product=product).delete()
    values = []
    for index, (name, value) in enumerate(characteristics, start=1):
        parameter = cache.parameter(name)
        if not parameter:
            continue
        values.append(ProductDynamicParameterValue(
            product=product,
            dynamic_parameter=parameter,
            value=value[:200],
            position=index,
        ))
    if values:
        ProductDynamicParameterValue.objects.bulk_create(values)


def _import_rows(rows, filename):
    created = 0
    updated = 0
    skipped = 0
    errors = []
    cache = _CatalogCache()

    for item in rows:
        fields = item['fields']
        article = _cell(fields.get('article'))
        product_id = _cell(fields.get('id'))
        try:
            if item.get('skip'):
                skipped += 1
                continue
            if not _cell(fields.get('name')) and not article and not product_id:
                skipped += 1
                continue
            if not article and not product_id:
                raise ValueError('Нет артикула')
            with transaction.atomic():
                product = None
                is_update = False
                if product_id.isdigit():
                    product = Product.objects.filter(id=int(product_id)).first()
                    is_update = product is not None
                if product is None and article:
                    product = Product.objects.filter(article=article).first()
                    is_update = product is not None
                if product is None:
                    product = Product()
                    is_update = False

                _apply_product_fields(product, fields, is_update, cache)
                product.save()
                _apply_relations(product, fields, cache)
                characteristics = list(item.get('characteristics') or [])
                unit = _cell(fields.get('unit'))
                if unit and not any(name.lower().startswith('ед') for name, _value in characteristics):
                    characteristics.insert(0, ('Ед. изм.', unit[:200]))
                _apply_characteristics(product, characteristics, cache)

            if is_update:
                updated += 1
            else:
                created += 1
        except Exception as exc:
            errors.append({
                'row': item.get('row'),
                'sheet': item.get('sheet') or '',
                'article': article,
                'error': str(exc),
            })

    return {
        'created': created,
        'updated': updated,
        'skipped': skipped,
        'errors': errors,
        'filename': filename,
    }


def _row_dict(raw_row):
    headers = list(raw_row.keys())
    values = [raw_row.get(key) for key in headers]
    fields, characteristics = _map_values(headers, values)
    return fields, characteristics


def import_products_csv(file_obj):
    raw = file_obj.read()
    if isinstance(raw, bytes):
        text = raw.decode('utf-8-sig')
    else:
        text = raw
    sample = text.splitlines()[0] if text else ''
    delimiter = _detect_delimiter(sample)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError('В файле нет заголовков')

    rows = []
    for index, raw_row in enumerate(reader, start=2):
        fields, characteristics = _row_dict(raw_row)
        rows.append({
            'row': index,
            'sheet': '',
            'fields': fields,
            'characteristics': characteristics,
            'skip': _is_section_row(fields, raw_row.values(), characteristics),
        })
    return _import_rows(rows, f'products-{datetime.now().strftime("%Y%m%d")}.csv')


def _is_xlsx(file_obj, name=''):
    filename = (name or getattr(file_obj, 'name', '') or '').lower()
    if filename.endswith(('.xlsx', '.xlsm')):
        return True
    position = file_obj.tell() if hasattr(file_obj, 'tell') else None
    header = file_obj.read(4)
    if hasattr(file_obj, 'seek') and position is not None:
        file_obj.seek(position)
    return header == b'PK\x03\x04'


SKIP_SHEET_KEYS = {'по прайсу', 'прайс'}


def parse_xlsx_rows(file_obj):
    from openpyxl import load_workbook

    raw = file_obj.read() if hasattr(file_obj, 'read') else file_obj
    if not isinstance(raw, (bytes, bytearray)):
        raise ValueError('Не удалось прочитать Excel-файл')
    workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    rows = []
    found_header = False
    try:
        for sheet in workbook.worksheets:
            if _norm_header_key(sheet.title) in SKIP_SHEET_KEYS:
                continue
            headers = None
            for index, values in enumerate(sheet.iter_rows(values_only=True), start=1):
                if headers is None:
                    if index <= 8 and _is_header_row(values):
                        headers = ['' if cell is None else str(cell) for cell in values]
                        found_header = True
                    elif index > 8:
                        break
                    continue
                fields, characteristics = _map_values(headers, values)
                rows.append({
                    'row': index,
                    'sheet': sheet.title,
                    'fields': fields,
                    'characteristics': characteristics,
                    'skip': _is_section_row(fields, values, characteristics),
                })
    finally:
        workbook.close()

    if not found_header:
        raise ValueError('В Excel нет листа с заголовками товара (название и артикул)')
    return rows


def import_products_xlsx(file_obj):
    original_name = getattr(file_obj, 'name', '') or 'products.xlsx'
    return _import_rows(parse_xlsx_rows(file_obj), original_name)


def import_products_file(file_obj):
    if hasattr(file_obj, 'seek'):
        file_obj.seek(0)
    name = getattr(file_obj, 'name', '') or ''
    if _is_xlsx(file_obj, name):
        if hasattr(file_obj, 'seek'):
            file_obj.seek(0)
        return import_products_xlsx(file_obj)
    if hasattr(file_obj, 'seek'):
        file_obj.seek(0)
    return import_products_csv(file_obj)
