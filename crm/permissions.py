import os

from rest_framework.permissions import BasePermission


class HasJournalToken(BasePermission):
    message = 'Нужен токен журнала доставки'

    def has_permission(self, request, view):
        expected = (os.getenv('CRM_JOURNAL_TOKEN') or '').strip()
        if not expected:
            return False
        provided = (
            request.headers.get('X-Crm-Journal-Token')
            or request.query_params.get('token')
            or ''
        ).strip()
        auth = request.headers.get('Authorization') or ''
        if auth.lower().startswith('bearer '):
            provided = provided or auth.split(' ', 1)[1].strip()
        return provided == expected


class IsStaffUser(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated)
