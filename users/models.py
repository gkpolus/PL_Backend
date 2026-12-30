from django.db import models
from django.contrib.auth.models import AbstractBaseUser, Permission, PermissionsMixin, Group
from django.contrib.auth import user_logged_in
from django.dispatch import receiver
from django.urls import reverse
from django.db.models.signals import post_save
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.db import transaction
from .managers import CustomUserManager
import random
import string
# ГЕНЕРИРУЕТ РЕФЕРАЛЬНЫЙ ПРОМОКОД ДЛЯ ПОЛЬЗОВАТЕЛЯ ПРИ ЕГО РЕГИСТРАЦИИ #
def generate_referral_code():
    return ''.join(random.choices(string.ascii_uppercase + string.ascii_lowercase + string.digits, k=15))
# Create your models here.
class CustomUser(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(max_length=254, unique=True, verbose_name='Почта', blank=True, null=True)
    first_name = models.CharField(u"Имя", max_length=100, blank=True, null=True)
    last_name = models.CharField(u"Фамилия", max_length=100, blank=True, null=True)
    patronymic = models.CharField(u"Отчество", max_length=100, blank=True, null=True)
    phone = models.CharField(max_length=24, blank=True, null=True, verbose_name='Телефон', unique=True)
    is_active = models.BooleanField(default=False, verbose_name='Activate', blank=True, null=True)
    is_admin = models.BooleanField(default=False, verbose_name='Administrator', blank=True, null=True)
    is_staff = models.BooleanField(_('staff status'), default=False, blank=True, null=True)
    is_superuser = models.BooleanField(_('super user'), default=False, blank=True, null=True)
    
    date_joined = models.DateTimeField(u'date joined', blank=True, null=True, default=timezone.now)
    last_login = models.DateTimeField(u'last login', blank=True, null=True)
    verificated = models.BooleanField(default=False, blank=True, null=True)

    FL = 'FL'
    UL = 'UL'

    TYPE_ROLE = [
        (FL, 'Физическое лицо'),
        (UL, 'Юридическое лицо'),
    ]

    type = models.CharField(max_length=6, choices=TYPE_ROLE, verbose_name='Type User', blank=True, null=True)
    ban = models.BooleanField(default=False, verbose_name='Baned')

    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = ['email', ]
    
    objects = CustomUserManager()

    def __str__(self):
        return f'{self.email}'

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'
        db_table = 'users'

    def get_absolute_url(self):
        return reverse('user_info', kwargs={'user_id': self.id})


class Company(models.Model):
    name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название компании")
    inn = models.CharField(max_length=255, blank=True, null=True, verbose_name="ИНН")
    ogrn = models.CharField(max_length=255, blank=True, null=True, verbose_name="ОГРН")
    kpp = models.CharField(max_length=255, blank=True, null=True, verbose_name="КПП")
    ul_address = models.TextField(blank=True, null=True, verbose_name="Юридический адрес")
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, verbose_name="Пользователь", related_name="user_company")

    class Meta:
        verbose_name = 'Компания'
        verbose_name_plural = 'Компании'

    def __str__(self):
        return self.name


class Bank(models.Model):
    name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название банка")
    inn = models.CharField(max_length=255, blank=True, null=True, verbose_name="ИНН")
    bik = models.CharField(max_length=255, blank=True, null=True, verbose_name="БИК")
    settlement = models.CharField(max_length=255, blank=True, null=True, verbose_name="Счёт")
    correspondent = models.CharField(max_length=255, blank=True, null=True, verbose_name="Корреспондентский")
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, verbose_name="Пользователь", related_name="user_bank")

    class Meta:
        verbose_name = 'Банк'
        verbose_name_plural = 'Банки'

    def __str__(self):
        return self.name



class Code(models.Model):
    code = models.CharField(max_length=4, blank=True, verbose_name='Смс код')
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, verbose_name='Пользователь')
    created_at = models.DateTimeField(auto_now=True, verbose_name='Время отправки кода')

    def __str__(self):
        return self.code

    class Meta:
        verbose_name = 'Смс код'
        verbose_name_plural = 'Смс коды'


# class Permission(models.Model):
#     """
#     Кастомная модель прав с предопределёнными типами действий
#     """
#     ACTION_CHOICES = [
#         ('view', 'Просмотр'),
#         ('create', 'Создание'),
#         ('edit', 'Редактирование'),
#         ('delete', 'Удаление'),
#         ('publish', 'Публикация'),
#         ('approve', 'Утверждение'),
#     ]
#
#     action = models.CharField(
#         "Тип действия",
#         max_length=20,
#         choices=ACTION_CHOICES,
#         default='view'
#     )
#     model_name = models.CharField("Название модели", max_length=100)
#     description = models.TextField("Описание", blank=True)
#
#     class Meta:
#         unique_together = ('action', 'model_name')  # Комбинация action+model должна быть уникальной
#         verbose_name = 'Право'
#         verbose_name_plural = 'Права'
#
#     def __str__(self):
#         return f"{self.get_action_display()} {self.model_name}"
#
#     @property
#     def codename(self):
#         """Автоматически генерируемое кодовое имя (например: 'view_product')"""
#         return f"{self.action}_{self.model_name}"

class UserPermission(models.Model):
    """
    Привязка прав к пользователю
    """
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)
    has_permission = models.BooleanField("Есть право?", default=True)

    class Meta:
        unique_together = ('user', 'permission')

class GroupPermission(models.Model):
    """
    Привязка прав к группе
    """
    group = models.ForeignKey(Group, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)
    has_permission = models.BooleanField("Есть право?", default=True)

    class Meta:
        unique_together = ('group', 'permission')

class Page(models.Model):
    """Разделы сайта: blog, catalog, admin..."""
    name = models.CharField(max_length=50, unique=True)  # Например: "blog", "catalog"
    title = models.CharField(max_length=100)  # Человекочитаемое название: "Блог", "Каталог"

    def __str__(self):
        return self.title

class PermissionType(models.Model):
    """Типы прав: view, create, delete, update"""
    name = models.CharField(max_length=50, unique=True)  # Ключ: "delete"
    title = models.CharField(max_length=100)  # Название: "Удаление"

    def __str__(self):
        return self.title

class UserRole(models.Model):
    """Роли пользователей: редактор, модератор..."""
    name = models.CharField(max_length=100, unique=True)
    permissions = models.ManyToManyField('Permission', blank=True)

    def __str__(self):
        return self.name

class Permission(models.Model):
    """Конкретное правило доступа"""
    page = models.ForeignKey(Page, on_delete=models.CASCADE)
    permission_type = models.ForeignKey(PermissionType, on_delete=models.CASCADE)

    class Meta:
        unique_together = [['page', 'permission_type']]

    def __str__(self):
        return f"{self.page.title} → {self.permission_type.title}"
# Расширяем стандартного пользователя
class UserProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='profile')
    roles = models.ManyToManyField(UserRole, blank=True)
    custom_permissions = models.ManyToManyField(Permission, blank=True)


class UserTotp(models.Model):
    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='totp',
        verbose_name='Пользователь',
    )
    secret_encrypted = models.TextField(verbose_name='Зашифрованный секрет')
    is_confirmed = models.BooleanField(default=False, verbose_name='Подтверждена')
    backup_codes = models.JSONField(default=list, blank=True, verbose_name='Хеши резервных кодов')
    last_used_timestep = models.BigIntegerField(null=True, blank=True, verbose_name='Последний шаг TOTP')
    failed_attempts = models.PositiveIntegerField(default=0, verbose_name='Неудачные попытки')
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='Дата подтверждения')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлена')

    class Meta:
        verbose_name = 'Двухфакторная аутентификация'
        verbose_name_plural = 'Двухфакторная аутентификация'

    def __str__(self):
        status = 'включена' if self.is_confirmed else 'не подтверждена'
        return f'TOTP {self.user_id}: {status}'


from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender=CustomUser)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)
@receiver(post_save, sender=CustomUser)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()
@receiver(user_logged_in)
def create_profile_on_login(sender, request, user, **kwargs):
    # Проверяем, существует ли профиль, если нет - создаем
    UserProfile.objects.get_or_create(user=user)

@receiver(post_save, sender=CustomUser)
def update_user_permissions(sender, instance, **kwargs):
    permissions_dict = {}

    # Права из ролей
    for role in instance.profile.roles.all():
        for perm in role.permissions.all():
            if perm.page.name not in permissions_dict:
                permissions_dict[perm.page.name] = {}
            permissions_dict[perm.page.name][perm.permission_type.name] = True

    # Индивидуальные права
    for perm in instance.profile.custom_permissions.all():
        if perm.page.name not in permissions_dict:
            permissions_dict[perm.page.name] = {}
        permissions_dict[perm.page.name][perm.permission_type.name] = True

    # Сохраняем в кеш (если нужно)
    instance._cached_permissions = permissions_dict