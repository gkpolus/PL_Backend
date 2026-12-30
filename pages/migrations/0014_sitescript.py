from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0013_contacts_max'),
    ]

    operations = [
        migrations.CreateModel(
            name='SiteScript',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=255, verbose_name='Название')),
                ('code', models.TextField(verbose_name='Код')),
                ('placement', models.CharField(choices=[('head', 'В head'), ('body_end', 'В конец body')], default='head', max_length=16, verbose_name='Место вставки')),
                ('is_enabled', models.BooleanField(default=True, verbose_name='Включён')),
                ('sort_order', models.PositiveIntegerField(default=0, verbose_name='Порядок')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Скрипт сайта',
                'verbose_name_plural': 'Скрипты сайта',
                'ordering': ['sort_order', 'id'],
            },
        ),
    ]
