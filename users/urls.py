from django.urls import path, include
from .views import UserUpdateView, SubmitFormView, CustomUserViewSet, RoleViewSet
from rest_framework.routers import DefaultRouter
from .views import (
    PermissionViewSet,
    UserPermissionViewSet,
    GroupPermissionViewSet
)
router = DefaultRouter()
router.register(r'api/permissions', PermissionViewSet)
router.register(r'api/user-permissions', UserPermissionViewSet)
router.register(r'api/group-permissions', GroupPermissionViewSet)
router.register(r'api/users', CustomUserViewSet)
router.register(r'api/roles/list', RoleViewSet)
urlpatterns = [
    path('api/user/update/', UserUpdateView.as_view(), name='user-update'),
    path('api/submit/', SubmitFormView.as_view(), name='company_bank_submit'),
] + router.urls