from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from backups.access import HasBackupsAdminPermission
from backups.models import DatabaseBackup
from backups.services import active_backup, archive_path, delete_backup, mark_stale_jobs, start_backup


class BackupsAdminView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [HasBackupsAdminPermission]


def _user_label(user):
    if not user:
        return ''
    name = ' '.join(part for part in (user.first_name, user.last_name) if part).strip()
    return name or user.phone or user.email or str(user.id)


def _payload(backup):
    return {
        'id': backup.id,
        'created_at': backup.created_at.isoformat() if backup.created_at else None,
        'updated_at': backup.updated_at.isoformat() if backup.updated_at else None,
        'finished_at': backup.finished_at.isoformat() if backup.finished_at else None,
        'created_by': _user_label(backup.created_by),
        'status': backup.status,
        'status_label': backup.get_status_display(),
        'stage': backup.stage,
        'stage_label': backup.get_stage_display(),
        'progress': backup.progress,
        'message': backup.message,
        'error': backup.error,
        'archive_name': backup.archive_name,
        'archive_size': backup.archive_size,
        'db_size': backup.db_size,
        'media_size': backup.media_size,
        'media_files': backup.media_files,
        'database_name': backup.database_name,
        'can_download': backup.status == DatabaseBackup.STATUS_READY and bool(backup.archive_name),
    }


class BackupListView(BackupsAdminView):
    def get(self, request):
        mark_stale_jobs()
        items = DatabaseBackup.objects.select_related('created_by').all()[:50]
        current = active_backup()
        return Response({
            'items': [_payload(item) for item in items],
            'active': _payload(current) if current else None,
        })

    def post(self, request):
        backup, current = start_backup(request.user)
        if current:
            return Response(
                {
                    'detail': 'Бэкап уже выполняется.',
                    'active': _payload(current),
                },
                status=409,
            )
        return Response(_payload(backup), status=201)


class BackupDetailView(BackupsAdminView):
    def get(self, request, pk):
        mark_stale_jobs()
        backup = get_object_or_404(DatabaseBackup.objects.select_related('created_by'), pk=pk)
        return Response(_payload(backup))

    def delete(self, request, pk):
        backup = get_object_or_404(DatabaseBackup, pk=pk)
        if backup.status in (DatabaseBackup.STATUS_PENDING, DatabaseBackup.STATUS_RUNNING):
            return Response({'detail': 'Нельзя удалить бэкап, пока он выполняется.'}, status=409)
        delete_backup(backup)
        return Response(status=204)


class BackupDownloadView(BackupsAdminView):
    backups_admin_action = 'view'

    def get(self, request, pk):
        backup = get_object_or_404(DatabaseBackup, pk=pk)
        path = archive_path(backup)
        if backup.status != DatabaseBackup.STATUS_READY or not path or not path.exists():
            raise Http404
        response = FileResponse(path.open('rb'), as_attachment=True, filename=backup.archive_name)
        response['Content-Type'] = 'application/zip'
        return response
