import re

_SENTINELS = {"", "undefined", "null", "none", "nan"}


def clean_text(value):
    """Пустые и мусорные значения из FormData не сохраняем как текст."""
    if value is None:
        return ""
    text = str(value).strip()
    if text.lower() in _SENTINELS:
        return ""
    return text


def normalize_phone(value):
    """
    Телефон для заявки: только цифры, не короче 10.
    8XXXXXXXXXX и 10 цифр приводим к 7XXXXXXXXXX.
    Буквы и строки вроде undefined сюда не проходят.
    """
    digits = re.sub(r"\D", "", clean_text(value))
    if len(digits) == 11 and digits[0] in "78":
        digits = "7" + digits[1:]
    elif len(digits) == 10:
        digits = "7" + digits
    if len(digits) < 11 or len(digits) > 15:
        return None
    return digits
