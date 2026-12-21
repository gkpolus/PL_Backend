import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='DatabaseBackup',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('finished_at', models.DateTimeField(blank=True, null=True)),
                ('status', models.CharField(choices=[('pending', 'В очереди'), ('running', 'Выполняется'), ('ready', 'Готов'), ('failed', 'Ошибка')], db_index=True, default='pending', max_length=16)),
                ('stage', models.CharField(choices=[('prepare', 'Подготовка'), ('database', 'Копирование базы'), ('media', 'Копирование файлов'), ('pack', 'Сборка архива'), ('done', 'Готово')], default='prepare', max_length=16)),
                ('progress', models.PositiveSmallIntegerField(default=0)),
                ('message', models.CharField(blank=True, default='', max_length=255)),
                ('error', models.TextField(blank=True, default='')),
                ('archive_name', models.CharField(blank=True, default='', max_length=255)),
                ('archive_size', models.BigIntegerField(default=0)),
                ('db_size', models.BigIntegerField(default=0)),
                ('media_size', models.BigIntegerField(default=0)),
                ('media_files', models.PositiveIntegerField(default=0)),
                ('database_name', models.CharField(blank=True, default='', max_length=128)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='database_backups', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Бэкап',
                'verbose_name_plural': 'Бэкапы',
                'ordering': ['-created_at'],
            },
        ),
    ]
