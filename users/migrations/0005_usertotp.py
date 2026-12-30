# Generated manually for TOTP two-factor authentication

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0004_code_created_at'),
    ]

    operations = [
        migrations.CreateModel(
            name='UserTotp',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('secret_encrypted', models.TextField(verbose_name='Зашифрованный секрет')),
                ('is_confirmed', models.BooleanField(default=False, verbose_name='Подтверждена')),
                ('backup_codes', models.JSONField(blank=True, default=list, verbose_name='Хеши резервных кодов')),
                ('last_used_timestep', models.BigIntegerField(blank=True, null=True, verbose_name='Последний шаг TOTP')),
                ('failed_attempts', models.PositiveIntegerField(default=0, verbose_name='Неудачные попытки')),
                ('confirmed_at', models.DateTimeField(blank=True, null=True, verbose_name='Дата подтверждения')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Создана')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Обновлена')),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='totp', to=settings.AUTH_USER_MODEL, verbose_name='Пользователь')),
            ],
            options={
                'verbose_name': 'Двухфакторная аутентификация',
                'verbose_name_plural': 'Двухфакторная аутентификация',
            },
        ),
    ]
