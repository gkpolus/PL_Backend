from django.db.models import Q

from users.models import Permission


RIGHT_TO_ACTION = {
    "view_transfer": "view",
    "add_transfer": "create",
    "change_transfer": "edit",
    "publish_transfer": "edit",
    "download_receipt": "edit",
}


def user_has_dobro_permission(user, action):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if getattr(user, "is_superuser", False):
        return True
    return Permission.objects.filter(
        page__name="dobropolus",
        permission_type__name=action,
    ).filter(
        Q(userrole__userprofile__user=user) | Q(userprofile__user=user)
    ).exists()


def allowed(user, right):
    action = RIGHT_TO_ACTION.get(right)
    if not action:
        return False
    return user_has_dobro_permission(user, action)
