from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'users'
    verbose_name = 'Пользователи'
    def ready(self):
        import users.signals
        from users.admin_2fa import patch_admin_site
        patch_admin_site()
