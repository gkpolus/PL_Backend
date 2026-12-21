import json
import os
import shutil
import subprocess
import threading
import time
import zipfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections, connection
from django.utils import timezone

from backups.models import DatabaseBackup


_start_lock = threading.Lock()
STALE_AFTER = timedelta(hours=6)


def backup_root():
    root = Path(getattr(settings, 'BACKUP_ROOT', settings.BASE_DIR / 'db_backups'))
    root.mkdir(parents=True, exist_ok=True)
    return root


def keep_count():
    return int(getattr(settings, 'BACKUP_KEEP', 10))


def archive_path(backup):
    if not backup.archive_name:
        return None
    return backup_root() / backup.archive_name


def mark_stale_jobs():
    cutoff = timezone.now() - STALE_AFTER
    stale = DatabaseBackup.objects.filter(
        status__in=(DatabaseBackup.STATUS_PENDING, DatabaseBackup.STATUS_RUNNING),
        updated_at__lt=cutoff,
    )
    for backup in stale:
        backup.status = DatabaseBackup.STATUS_FAILED
        backup.error = 'Процесс бэкапа прервался или завис.'
        backup.message = 'Ошибка'
        backup.finished_at = timezone.now()
        backup.save(update_fields=['status', 'error', 'message', 'finished_at', 'updated_at'])
        _cleanup_work_dir(backup.id)


def active_backup():
    mark_stale_jobs()
    return DatabaseBackup.objects.filter(
        status__in=(DatabaseBackup.STATUS_PENDING, DatabaseBackup.STATUS_RUNNING),
    ).first()


def start_backup(user):
    with _start_lock:
        current = active_backup()
        if current:
            return None, current
        backup = DatabaseBackup.objects.create(
            created_by=user if getattr(user, 'is_authenticated', False) else None,
            status=DatabaseBackup.STATUS_PENDING,
            stage=DatabaseBackup.STAGE_PREPARE,
            progress=0,
            message='Ожидание запуска',
            database_name=settings.DATABASES['default'].get('NAME', ''),
        )
        thread = threading.Thread(target=run_backup, args=(backup.id,), daemon=True)
        thread.start()
        return backup, None


def delete_backup(backup):
    path = archive_path(backup)
    if path and path.exists():
        path.unlink()
    _cleanup_work_dir(backup.id)
    backup.delete()


def run_backup(backup_id):
    close_old_connections()
    try:
        backup = DatabaseBackup.objects.get(pk=backup_id)
        _set_progress(backup, DatabaseBackup.STATUS_RUNNING, DatabaseBackup.STAGE_PREPARE, 1, 'Подготовка')
        work_dir = _work_dir(backup.id)
        if work_dir.exists():
            shutil.rmtree(work_dir)
        work_dir.mkdir(parents=True, exist_ok=True)

        dump_path = work_dir / 'database.dump'
        db_size = _dump_database(backup, dump_path)

        media_files, media_size = _collect_media_stats()
        _set_progress(
            backup,
            DatabaseBackup.STATUS_RUNNING,
            DatabaseBackup.STAGE_MEDIA,
            50,
            f'Копирование файлов: 0 из {media_files}',
        )

        stamp = timezone.localtime(backup.created_at).strftime('%Y-%m-%d_%H-%M-%S')
        archive_name = f'gk-polus-backup-{stamp}-{backup.id}.zip'
        archive_file = backup_root() / archive_name
        packed_media_files, packed_media_size = _pack_archive(
            backup, archive_file, dump_path, media_files,
        )

        _apply_retention(keep_id=backup.id)

        backup.status = DatabaseBackup.STATUS_READY
        backup.stage = DatabaseBackup.STAGE_DONE
        backup.progress = 100
        backup.message = 'Бэкап готов'
        backup.error = ''
        backup.archive_name = archive_name
        backup.archive_size = archive_file.stat().st_size if archive_file.exists() else 0
        backup.db_size = db_size
        backup.media_size = packed_media_size or media_size
        backup.media_files = packed_media_files
        backup.finished_at = timezone.now()
        backup.save()
    except Exception as exc:
        close_old_connections()
        backup = DatabaseBackup.objects.filter(pk=backup_id).first()
        if backup:
            backup.status = DatabaseBackup.STATUS_FAILED
            backup.message = 'Ошибка'
            backup.error = str(exc)[:4000]
            backup.finished_at = timezone.now()
            backup.save(update_fields=['status', 'message', 'error', 'finished_at', 'updated_at'])
        archive_name = getattr(backup, 'archive_name', '') if backup else ''
        if archive_name:
            failed_archive = backup_root() / archive_name
            if failed_archive.exists():
                failed_archive.unlink()
    finally:
        _cleanup_work_dir(backup_id)
        close_old_connections()


def _pg_dump_bin():
    found = []
    root = Path('/usr/lib/postgresql')
    if root.is_dir():
        for binary in root.glob('*/bin/pg_dump'):
            try:
                version = int(binary.parent.parent.name)
            except ValueError:
                continue
            found.append((version, str(binary)))
    if found:
        found.sort(reverse=True)
        return found[0][1]
    return shutil.which('pg_dump')


def _dump_database(backup, dump_path):
    db = settings.DATABASES['default']
    engine = db.get('ENGINE', '')
    if 'postgresql' not in engine:
        raise RuntimeError('Полный дамп поддерживается только для PostgreSQL.')

    pg_dump = _pg_dump_bin()
    if not pg_dump:
        raise RuntimeError('На сервере не найден pg_dump. Установите postgresql-client-18.')

    estimated = _estimate_dump_size()
    env = os.environ.copy()
    if db.get('PASSWORD'):
        env['PGPASSWORD'] = str(db['PASSWORD'])

    command = [
        pg_dump,
        '-h', str(db.get('HOST') or 'localhost'),
        '-p', str(db.get('PORT') or '5432'),
        '-U', str(db.get('USER') or ''),
        '-d', str(db.get('NAME') or ''),
        '-Fc',
        '--no-owner',
        '--no-acl',
        '-f', str(dump_path),
    ]
    _set_progress(backup, DatabaseBackup.STATUS_RUNNING, DatabaseBackup.STAGE_DATABASE, 5, 'Копирование базы данных')
    process = subprocess.Popen(
        command,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    while process.poll() is None:
        current_size = dump_path.stat().st_size if dump_path.exists() else 0
        ratio = min(current_size / estimated, 0.98) if estimated else 0
        progress = 5 + int(ratio * 44)
        _set_progress(
            backup,
            DatabaseBackup.STATUS_RUNNING,
            DatabaseBackup.STAGE_DATABASE,
            progress,
            'Копирование базы данных',
        )
        time.sleep(0.8)

    stderr = (process.stderr.read() if process.stderr else '') or ''
    if process.returncode != 0:
        raise RuntimeError(stderr.strip() or f'pg_dump завершился с кодом {process.returncode}')
    if not dump_path.exists() or dump_path.stat().st_size == 0:
        raise RuntimeError('pg_dump не создал файл дампа.')
    return dump_path.stat().st_size


def _estimate_dump_size():
    last = (
        DatabaseBackup.objects.filter(status=DatabaseBackup.STATUS_READY, db_size__gt=0)
        .order_by('-created_at')
        .first()
    )
    if last:
        return max(int(last.db_size), 1)
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_database_size(current_database())')
            size = cursor.fetchone()[0] or 1
        return max(int(size * 0.35), 1)
    except Exception:
        return 50 * 1024 * 1024


def _collect_media_stats():
    if getattr(settings, 'USE_S3_MEDIA', False):
        client, bucket, prefix = _s3_client()
        files = list(_iter_s3_keys(client, bucket, prefix))
        total_size = sum(item['size'] for item in files)
        return len(files), total_size

    media_root = Path(settings.MEDIA_ROOT)
    if not media_root.exists():
        return 0, 0
    count = 0
    total_size = 0
    for path in media_root.rglob('*'):
        if path.is_file():
            count += 1
            total_size += path.stat().st_size
    return count, total_size


def _pack_archive(backup, archive_file, dump_path, media_files):
    if archive_file.exists():
        archive_file.unlink()

    packed_files = 0
    packed_size = 0
    manifest = {
        'created_at': backup.created_at.isoformat(),
        'database': backup.database_name,
        'includes': ['database', 'media'],
        'format': 'pg_dump custom',
    }

    with zipfile.ZipFile(archive_file, 'w', compression=zipfile.ZIP_DEFLATED, allowZip64=True) as archive:
        archive.write(dump_path, arcname='database.dump')
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))

        if getattr(settings, 'USE_S3_MEDIA', False):
            packed_files, packed_size = _add_s3_media(backup, archive, media_files)
        else:
            packed_files, packed_size = _add_local_media(backup, archive, media_files)

        _set_progress(backup, DatabaseBackup.STATUS_RUNNING, DatabaseBackup.STAGE_PACK, 96, 'Сборка архива')

    return packed_files, packed_size


def _add_local_media(backup, archive, media_files):
    media_root = Path(settings.MEDIA_ROOT)
    packed_files = 0
    packed_size = 0
    if not media_root.exists():
        return 0, 0
    for path in media_root.rglob('*'):
        if not path.is_file():
            continue
        relative = path.relative_to(media_root).as_posix()
        archive.write(path, arcname=f'media/{relative}')
        packed_files += 1
        packed_size += path.stat().st_size
        _media_progress(backup, packed_files, media_files)
    return packed_files, packed_size


def _add_s3_media(backup, archive, media_files):
    client, bucket, prefix = _s3_client()
    packed_files = 0
    packed_size = 0
    work_dir = _work_dir(backup.id)
    for item in _iter_s3_keys(client, bucket, prefix):
        key = item['key']
        relative = key[len(prefix):] if key.startswith(prefix) else key
        if not relative or relative.endswith('/'):
            continue
        local_path = work_dir / 's3' / relative
        local_path.parent.mkdir(parents=True, exist_ok=True)
        client.download_file(bucket, key, str(local_path))
        archive.write(local_path, arcname=f'media/{relative}')
        packed_files += 1
        packed_size += item['size'] or local_path.stat().st_size
        _media_progress(backup, packed_files, media_files)
        try:
            local_path.unlink()
        except OSError:
            pass
    return packed_files, packed_size


def _iter_s3_keys(client, bucket, prefix):
    paginator = client.get_paginator('list_objects_v2')
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get('Contents') or []:
            key = obj.get('Key') or ''
            if not key or key.endswith('/'):
                continue
            yield {'key': key, 'size': int(obj.get('Size') or 0)}


def _s3_client():
    import boto3
    from botocore.client import Config

    client = boto3.client(
        's3',
        endpoint_url=getattr(settings, 'AWS_S3_ENDPOINT_URL', None),
        aws_access_key_id=getattr(settings, 'AWS_ACCESS_KEY_ID', None),
        aws_secret_access_key=getattr(settings, 'AWS_SECRET_ACCESS_KEY', None),
        region_name=getattr(settings, 'AWS_S3_REGION_NAME', None),
        config=Config(
            s3={'addressing_style': getattr(settings, 'AWS_S3_ADDRESSING_STYLE', 'path')},
            signature_version=getattr(settings, 'AWS_S3_SIGNATURE_VERSION', 's3v4'),
        ),
    )
    bucket = settings.AWS_STORAGE_BUCKET_NAME
    prefix = str(getattr(settings, 'AWS_LOCATION_MEDIA', 'media')).strip('/')
    if prefix:
        prefix = prefix + '/'
    return client, bucket, prefix


def _media_progress(backup, packed_files, media_files):
    total = max(media_files, 1)
    ratio = min(packed_files / total, 1)
    progress = 50 + int(ratio * 44)
    if packed_files == 1 or packed_files == media_files or packed_files % 15 == 0:
        _set_progress(
            backup,
            DatabaseBackup.STATUS_RUNNING,
            DatabaseBackup.STAGE_MEDIA,
            progress,
            f'Копирование файлов: {packed_files} из {media_files}',
        )


def _apply_retention(keep_id):
    keep = keep_count()
    ready = list(
        DatabaseBackup.objects.filter(status=DatabaseBackup.STATUS_READY)
        .exclude(pk=keep_id)
        .order_by('-created_at')
    )
    extra = ready[max(keep - 1, 0):]
    for backup in extra:
        delete_backup(backup)


def _set_progress(backup, status, stage, progress, message):
    backup.status = status
    backup.stage = stage
    backup.progress = max(0, min(int(progress), 100))
    backup.message = message
    backup.save(update_fields=['status', 'stage', 'progress', 'message', 'updated_at'])


def _work_dir(backup_id):
    return backup_root() / f'.work-{backup_id}'


def _cleanup_work_dir(backup_id):
    work_dir = _work_dir(backup_id)
    if work_dir.exists():
        shutil.rmtree(work_dir, ignore_errors=True)
