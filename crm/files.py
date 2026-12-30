import base64
import os

from crm.exceptions import BitrixError

MAX_FILES = 10
MAX_FILE_SIZE = 15 * 1024 * 1024
ALLOWED_EXTENSIONS = {
    '.pdf', '.doc', '.docx', '.xls', '.xlsx',
    '.jpg', '.jpeg', '.png', '.webp', '.zip', '.txt',
}


def validate_uploaded_files(files):
    files = list(files or [])
    if len(files) > MAX_FILES:
        return 'Можно прикрепить не больше 10 файлов'
    for uploaded in files:
        name = getattr(uploaded, 'name', '') or ''
        ext = os.path.splitext(name)[1].lower()
        size = getattr(uploaded, 'size', 0) or 0
        if ext not in ALLOWED_EXTENSIONS:
            return 'Недопустимый формат файла'
        if size > MAX_FILE_SIZE:
            return 'Файл больше 15 МБ'
    return None


def encode_stored_file(stored):
    stored.file.open('rb')
    try:
        content = stored.file.read()
    finally:
        stored.file.close()
    if not content:
        raise BitrixError('FILE_EMPTY')
    filename = os.path.basename(stored.file.name)
    return {
        'fileData': [filename, base64.b64encode(content).decode('ascii')],
    }
