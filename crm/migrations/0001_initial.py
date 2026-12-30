from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='CrmDelivery',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('originator', models.CharField(default='POLUS_SITE', max_length=64)),
                ('origin_id', models.CharField(max_length=128)),
                ('route', models.CharField(max_length=64)),
                ('source_kind', models.CharField(max_length=64)),
                ('source_id', models.PositiveIntegerField()),
                ('request_key', models.CharField(blank=True, max_length=64, null=True, unique=True)),
                ('accepted_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('state', models.CharField(choices=[('pending', 'В очереди'), ('done', 'Передано всё'), ('partial', 'Лид есть, часть данных не дошла'), ('error', 'Ошибка или ручной разбор')], default='pending', max_length=16)),
                ('lead_id', models.PositiveIntegerField(blank=True, null=True)),
                ('contact_id', models.PositiveIntegerField(blank=True, null=True)),
                ('delivered_at', models.DateTimeField(blank=True, null=True)),
                ('attempts', models.PositiveIntegerField(default=0)),
                ('error_code', models.CharField(blank=True, max_length=64, null=True)),
                ('next_retry_at', models.DateTimeField(blank=True, null=True)),
                ('files_expected', models.PositiveIntegerField(default=0)),
                ('files_delivered', models.PositiveIntegerField(default=0)),
                ('product_rows_expected', models.PositiveIntegerField(default=0)),
                ('product_rows_delivered', models.PositiveIntegerField(default=0)),
                ('conflict_contact_ids', models.JSONField(blank=True, default=list)),
                ('next_action', models.CharField(blank=True, default='', max_length=128)),
            ],
            options={
                'verbose_name': 'Доставка в Битрикс24',
                'verbose_name_plural': 'Доставки в Битрикс24',
            },
        ),
        migrations.CreateModel(
            name='CrmJournalSnapshot',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('snapshot_id', models.CharField(max_length=64, unique=True)),
                ('generated_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('filters', models.JSONField(default=dict)),
                ('item_ids', models.JSONField(default=list)),
                ('total', models.PositiveIntegerField(default=0)),
            ],
            options={
                'verbose_name': 'Снимок журнала доставки',
                'verbose_name_plural': 'Снимки журнала доставки',
            },
        ),
        migrations.AddIndex(
            model_name='crmdelivery',
            index=models.Index(fields=['updated_at', 'origin_id'], name='crm_crmdeli_updated_8966de_idx'),
        ),
        migrations.AddIndex(
            model_name='crmdelivery',
            index=models.Index(fields=['accepted_at'], name='crm_crmdeli_accepte_c91349_idx'),
        ),
        migrations.AddIndex(
            model_name='crmdelivery',
            index=models.Index(fields=['state', 'next_retry_at'], name='crm_crmdeli_state_76f051_idx'),
        ),
        migrations.AddConstraint(
            model_name='crmdelivery',
            constraint=models.UniqueConstraint(fields=('originator', 'origin_id'), name='crm_delivery_origin_unique'),
        ),
    ]
