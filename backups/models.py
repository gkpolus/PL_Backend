from django.conf import settings
from django.db import models


class DatabaseBackup(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_RUNNING = 'running'
    STATUS_READY = 'ready'
    STATUS_FAILED = 'failed'
    STATUS_CHOICES = (
        (STATUS_PENDING, 'В очереди'),
        (STATUS_RUNNING, 'Выполняется'),
        (STATUS_READY, 'Готов'),
        (STATUS_FAILED, 'Ошибка'),
    )

    STAGE_PREPARE = 'prepare'
    STAGE_DATABASE = 'database'
    STAGE_MEDIA = 'media'
    STAGE_PACK = 'pack'
    STAGE_DONE = 'done'
    STAGE_CHOICES = (
        (STAGE_PREPARE, 'Подготовка'),
        (STAGE_DATABASE, 'Копирование базы'),
        (STAGE_MEDIA, 'Копирование файлов'),
        (STAGE_PACK, 'Сборка архива'),
        (STAGE_DONE, 'Готово'),
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    finished_at = models.DateTimeField(blank=True, null=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='database_backups',
    )
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    stage = models.CharField(max_length=16, choices=STAGE_CHOICES, default=STAGE_PREPARE)
    progress = models.PositiveSmallIntegerField(default=0)
    message = models.CharField(max_length=255, blank=True, default='')
    error = models.TextField(blank=True, default='')
    archive_name = models.CharField(max_length=255, blank=True, default='')
    archive_size = models.BigIntegerField(default=0)
    db_size = models.BigIntegerField(default=0)
    media_size = models.BigIntegerField(default=0)
    media_files = models.PositiveIntegerField(default=0)
    database_name = models.CharField(max_length=128, blank=True, default='')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Бэкап'
        verbose_name_plural = 'Бэкапы'

    def __str__(self):
        return f'Бэкап #{self.pk} ({self.status})'
