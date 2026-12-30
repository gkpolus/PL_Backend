"""
URL configuration for settings project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include, re_path
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from rest_framework import routers, serializers, viewsets, permissions
from rest_framework_simplejwt.views import TokenRefreshView
from users.totp_views import (
    AdminLoginVerifyView,
    AdminLoginView,
    AdminTotpResetView,
    AdminTotpStatusView,
    PasswordTokenObtainPairView,
)

from orders.views import PaymentWebhookView
from products.views import ProductCreateAPIView, ProductGroupCreateAPIView, CopyProductCreateAPIView, DocumentAPIView, \
    ProductsByIdsAPIView, download_documents_zip, ProductFilterOptionsView, BoothCreateAPIView, BoothGroupAPIView, \
    RelevantBooths
from mcp_gateway import oauth as mcp_oauth
from users.views import JWTRegisterView, JWTLogoutView, UserProfileInfoView, VerifyCodeView, JWTLoginView, \
    UserCreateAPIView, PermissionCheckView, PageListView, PermissionListView, UserPermissionsView, RoleListView, \
    VerificationDeliveryStatusView, YandexAuthView, VkAuthView

router = routers.DefaultRouter()
# router.register(r'users', UserViewSet)

schema_view = get_schema_view(
    openapi.Info(
        title="API документация к SHOP_2025",
        default_version='v1',
        description="Документация к API",
        terms_of_service="https://www.google.com/policies/terms/",
        contact=openapi.Contact(email="contact@yourapi.local"),
        license=openapi.License(name="BSD License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)


urlpatterns = [
    path('.well-known/oauth-protected-resource', mcp_oauth.protected_resource),
    path('.well-known/oauth-protected-resource/', mcp_oauth.protected_resource),
    path('.well-known/oauth-protected-resource/mcp', mcp_oauth.protected_resource),
    path('.well-known/oauth-protected-resource/mcp/', mcp_oauth.protected_resource),
    path('.well-known/oauth-authorization-server', mcp_oauth.authorization_server),
    path('.well-known/oauth-authorization-server/', mcp_oauth.authorization_server),
    path('.well-known/openid-configuration', mcp_oauth.authorization_server),
    path('.well-known/openid-configuration/', mcp_oauth.authorization_server),
    path('oauth/authorize', mcp_oauth.authorize),
    path('oauth/authorize/', mcp_oauth.authorize),
    path('oauth/token', mcp_oauth.token),
    path('oauth/token/', mcp_oauth.token),
    path('oauth/register', mcp_oauth.register),
    path('oauth/register/', mcp_oauth.register),
    path('admin/', admin.site.urls),
    path("ckeditor5/", include('django_ckeditor_5.urls')),
    path('', include(router.urls)),
    path("api/filter-options/", ProductFilterOptionsView.as_view(), name="product-filter-options"),
    path("api/download-documents-zip/", download_documents_zip, name="download-documents-zip"),
    path('api/register/', JWTRegisterView.as_view(), name='jwt_register'),
    path('api/verify-code/', VerifyCodeView.as_view(), name='verify_code'),
    path('api/verification-status/', VerificationDeliveryStatusView.as_view(), name='verification_status'),
    path('api/auth/yandex/', YandexAuthView.as_view(), name='yandex_auth'),
    path('api/auth/vk/', VkAuthView.as_view(), name='vk_auth'),
    path('api/logout/', JWTLogoutView.as_view(), name='jwt_logout'),
    path('api/token/', PasswordTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/admin/login/', AdminLoginView.as_view(), name='admin_login'),
    path('api/admin/login/verify/', AdminLoginVerifyView.as_view(), name='admin_login_verify'),
    path('api/admin/totp-status/', AdminTotpStatusView.as_view(), name='admin_totp_status'),
    path('api/users/<int:user_id>/reset-2fa/', AdminTotpResetView.as_view(), name='admin_totp_reset'),
    path('api/profile-info/', UserProfileInfoView.as_view(), name='user_profile'),
    path('api-auth/', include('rest_framework.urls')),
    path('api/', include('catalog.urls')),
    path('api/products/by-ids/', ProductsByIdsAPIView.as_view(), name='products-by-ids'),
    path('api/', include('products.urls')),
    path('api/', include('sales.urls')),
    path('api/', include('reviews.urls')),
    path('api/', include('faqs.urls')),
    path('api/', include('carts.urls')),
    path('api/', include('orders.urls')),
    path('api/', include('blog.urls')),
    path('api/', include('news.urls')),
    path('api/', include('vacancies.urls')),
    path('api/mcp/', include('mcp_gateway.urls')),
    path('api/backups/', include('backups.urls')),
    path('api/dobropolus/', include('dobropolus.urls')),
    path('api/pages/', PageListView.as_view()),
    path('api/permissions/', PermissionListView.as_view()),
    path('api/roles/', RoleListView.as_view()),
    path('api/pages/', PageListView.as_view()),
    path('api/permissions/', PermissionListView.as_view()),
    path('api/users/<int:user_id>/permissions/', UserPermissionsView.as_view()),
    path('api/booth-create/', BoothCreateAPIView.as_view(), name='booth-create'),
    path('api/get-booths/', RelevantBooths.as_view(), name="get-booths"),
    path('api/product-create/', ProductCreateAPIView.as_view(), name='product-create'),
    path('api/copy-product-create/', CopyProductCreateAPIView.as_view(), name='copy-product-create'),
    path('api/documents-create/', DocumentAPIView.as_view(), name='document-create'),
    path('api/documents-update/<int:pk>/', DocumentAPIView.as_view(), name='document-update'),
    path('api/now-group/', ProductGroupCreateAPIView.as_view(), name='now-group'),
    path('api/now-group-booth/', BoothGroupAPIView.as_view(), name='now-group-booth'),
    path('api/tickets/', include('tickets.urls')),
    path('api/crm/', include('crm.urls')),
    re_path(r'^api/pages/', include('pages.urls')),
    path('api/login/', JWTLoginView.as_view(), name='jwt_login'),
    path('api/logout/', JWTLogoutView.as_view(), name='jwt_logout'),
    path('api/register/', JWTRegisterView.as_view(), name='jwt_register'),
    path('api/token/', PasswordTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/profile-info/', UserProfileInfoView.as_view(), name='user_profile'),
    path('api/users/now/', UserCreateAPIView.as_view(), name='user-create'),
    # path('api/categories/update_order/', update_category_order, name='update_category_order'),
    path('', include('users.urls')),
    path('api/callback/', PaymentWebhookView.as_view(), name='payment-webhook'),
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
