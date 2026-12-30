import re

MAX_BUTTONS = 4
MAX_IMAGE_BYTES = 10 * 1024 * 1024

_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')
_URL_RE = re.compile(r'^(/(?![/\\])|#|https?://[^\s/]|tel:|mailto:)', re.IGNORECASE)


def clean_buttons(value):
    """Проверяет кнопки баннера. Пустой color означает кнопку без цвета."""
    if value in (None, ''):
        return []
    if not isinstance(value, list):
        raise ValueError('Кнопки должны быть списком')
    if len(value) > MAX_BUTTONS:
        raise ValueError(f'На одном баннере может быть не больше {MAX_BUTTONS} кнопок')

    cleaned = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            raise ValueError(f'Кнопка {index}: неверный формат')
        label = str(item.get('label') or '').strip()
        url = str(item.get('url') or '').strip()
        color = str(item.get('color') or '').strip().lower()

        if not label:
            raise ValueError(f'Кнопка {index}: укажите название')
        if len(label) > 120:
            raise ValueError(f'Кнопка {index}: название длиннее 120 символов')
        if not url:
            raise ValueError(f'Кнопка {index}: укажите ссылку')
        if len(url) > 500 or not _URL_RE.match(url) or any(ord(ch) < 32 for ch in url):
            raise ValueError(f'Кнопка {index}: ссылка должна начинаться с /, #, https://, tel: или mailto:')
        if color and not _COLOR_RE.match(color):
            raise ValueError(f'Кнопка {index}: цвет должен быть в формате #rrggbb')

        cleaned.append({'label': label, 'url': url, 'color': color})
    return cleaned
