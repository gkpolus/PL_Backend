from django.db import models
from django.utils import timezone


ORIGINATOR_ID = 'POLUS_SITE'

STATE_PENDING = 'pending'
STATE_DONE = 'done'
STATE_PARTIAL = 'partial'
STATE_ERROR = 'error'

STATE_CHOICES = [
    (STATE_PENDING, 'В очереди'),
    (STATE_DONE, 'Передано всё'),
    (STATE_PARTIAL, 'Лид есть, часть данных не дошла'),
    (STATE_ERROR, 'Ошибка или ручной разбор'),
]


class CrmDelivery(models.Model):
    originator = models.CharField(max_length=64, default=ORIGINATOR_ID)
    origin_id = models.CharField(max_length=128)
    route = models.CharField(max_length=64)
    source_kind = models.CharField(max_length=64)
    source_id = models.PositiveIntegerField()
    request_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    accepted_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)
    state = models.CharField(max_length=16, choices=STATE_CHOICES, default=STATE_PENDING)
    lead_id = models.PositiveIntegerField(null=True, blank=True)
    contact_id = models.PositiveIntegerField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    error_code = models.CharField(max_length=64, null=True, blank=True)
    next_retry_at = models.DateTimeField(null=True, blank=True)
    files_expected = models.PositiveIntegerField(default=0)
    files_delivered = models.PositiveIntegerField(default=0)
    product_rows_expected = models.PositiveIntegerField(default=0)
    product_rows_delivered = models.PositiveIntegerField(default=0)
    conflict_contact_ids = models.JSONField(default=list, blank=True)
    next_action = models.CharField(max_length=128, blank=True, default='')

    class Meta:
        verbose_name = 'Доставка в Битрикс24'
        verbose_name_plural = 'Доставки в Битрикс24'
        constraints = [
            models.UniqueConstraint(
                fields=['originator', 'origin_id'],
                name='crm_delivery_origin_unique',
            ),
        ]
        indexes = [
            models.Index(fields=['updated_at', 'origin_id']),
            models.Index(fields=['accepted_at']),
            models.Index(fields=['state', 'next_retry_at']),
        ]

    def __str__(self):
        return self.origin_id

    def touch(self, **fields):
        for key, value in fields.items():
            setattr(self, key, value)
        self.updated_at = timezone.now()
        update_fields = list(fields.keys()) + ['updated_at']
        self.save(update_fields=update_fields)


class CrmJournalSnapshot(models.Model):
    snapshot_id = models.CharField(max_length=64, unique=True)
    generated_at = models.DateTimeField(default=timezone.now)
    filters = models.JSONField(default=dict)
    item_ids = models.JSONField(default=list)
    total = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = 'Снимок журнала доставки'
        verbose_name_plural = 'Снимки журнала доставки'
