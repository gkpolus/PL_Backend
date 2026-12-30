from django.contrib import admin

from backups.models import DatabaseBackup


@admin.register(DatabaseBackup)
class DatabaseBackupAdmin(admin.ModelAdmin):
    list_display = ('id', 'created_at', 'status', 'stage', 'progress', 'archive_size', 'created_by')
    list_filter = ('status', 'stage')
    readonly_fields = (
        'created_at', 'updated_at', 'finished_at', 'created_by', 'status', 'stage',
        'progress', 'message', 'error', 'archive_name', 'archive_size', 'db_size',
        'media_size', 'media_files', 'database_name',
    )
