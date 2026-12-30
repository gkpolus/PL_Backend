from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0009_wholesale_builders'),
    ]

    operations = [
        migrations.CreateModel(
            name='partner',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('content', models.JSONField(blank=True, null=True)),
                ('updated_at', models.DateTimeField(auto_now=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True, null=True)),
            ],
            options={
                'verbose_name': 'Стань нашим партнёром',
                'verbose_name_plural': 'Стань нашим партнёром',
            },
        ),
    ]
