from django.contrib import admin
from unfold.admin import ModelAdmin

from users.admin_2fa import reset_totp_for_users
from users.forms import CustomUserCreationForm
from users.models import Company, Bank, CustomUser, Code, Permission, UserPermission, GroupPermission, UserProfile, \
    UserRole, PermissionType, Page, UserTotp
from django.contrib.auth.admin import UserAdmin

# Register your models here.
# admin.site.register(Company)
# admin.site.register(Bank)
# admin.site.register(CustomUser)

@admin.register(Company)
class CustomAdminClass(ModelAdmin):
    model = Company
    search_fields = ('name',)
    list_display = ('name', 'inn')
    list_filter = ('name', 'inn')
@admin.register(Bank)
class CustomAdminClass(ModelAdmin):
    model = Bank
    search_fields = ('name',)
    list_display = ('name', 'inn')
    list_filter = ('name', 'inn')
@admin.register(CustomUser)
class CustomAdminClass(ModelAdmin):  # Наследуем от ModelAdmin из unfold
    ordering = ['phone']
    model = CustomUser
    list_display = ('email', 'phone', 'first_name', 'last_name', 'patronymic', 'is_staff', 'is_active', 'totp_status')
    list_filter = ('is_staff', 'phone', 'is_active',)
    search_fields = ('email', 'phone', 'first_name', 'last_name', 'patronymic',)
    actions = [reset_totp_for_users]
    readonly_fields = ('totp_status',)
    fieldsets = (
        (None, {
            'fields': ('email', 'password')  # Поле пароля будет автоматически управляться UserAdmin
        }),
        ('Личная информация', {
            'fields': ('first_name', 'last_name', 'patronymic', 'phone',)
        }),
        ('Разрешения', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')
        }),
        ('Важные даты', {
            'fields': ('last_login', 'date_joined')
        }),
        ('Дополнительная информация', {
            'fields': ('totp_status',)
        }),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'phone')  # Используем поля для создания пароля
        }),
    )
    add_form = CustomUserCreationForm  # Указываем кастомную форму для создания пользователя

    @admin.display(description='2FA')
    def totp_status(self, obj):
        totp = getattr(obj, 'totp', None)
        if totp and totp.is_confirmed:
            return 'Включена'
        return 'Не настроена'




@admin.register(Code)
class CodeAdmin(ModelAdmin):
    pass


@admin.register(UserTotp)
class UserTotpAdmin(ModelAdmin):
    list_display = ('user', 'is_confirmed', 'confirmed_at', 'failed_attempts')
    readonly_fields = ('user', 'is_confirmed', 'confirmed_at', 'failed_attempts', 'created_at', 'updated_at')
    exclude = ('secret_encrypted', 'backup_codes', 'last_used_timestep')
    search_fields = ('user__phone', 'user__email')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    pass
    # list_display = ('codename', 'name', 'description')
    # search_fields = ('codename', 'name')

@admin.register(UserPermission)
class UserPermissionAdmin(admin.ModelAdmin):
    pass
#     list_display = ('user', 'permission', 'has_permission')
#     list_filter = ('user', 'permission')

@admin.register(GroupPermission)
class GroupPermissionAdmin(admin.ModelAdmin):
    pass
#     list_display = ('group', 'permission', 'has_permission')
#     list_filter = ('group', 'permission')

@admin.register(UserProfile)
class UserProfileAdmin(ModelAdmin):
    pass

@admin.register(UserRole)
class UserRoleAdmin(ModelAdmin):
    pass

@admin.register(PermissionType)
class PermissionTypeAdmin(ModelAdmin):
    pass

@admin.register(Page)
class PageAdmin(ModelAdmin):
    pass