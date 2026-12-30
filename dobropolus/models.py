from uuid import uuid4

from django.db import models
from django.db.models import Q


class Transfer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    date = models.DateField(db_index=True)
    fund = models.CharField(max_length=140)
    purpose = models.CharField(max_length=240)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    published = models.BooleanField(default=False, db_index=True)
    revision = models.PositiveIntegerField(default=1)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-updated", "id"]
        default_permissions = ("view", "add", "change")
        permissions = [
            ("publish_transfer", "Подтверждать и снимать переводы ДОБРОПОЛЮС"),
            ("download_receipt", "Скачивать чеки ДОБРОПОЛЮС"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="dobro_amount_positive"),
            models.UniqueConstraint(fields=["date","fund","purpose","amount"], name="dobro_exact_duplicate"),
        ]


class Receipt(models.Model):
    transfer = models.OneToOneField(Transfer, on_delete=models.PROTECT, related_name="receipt")
    content = models.BinaryField()
    digest = models.CharField(max_length=64, unique=True)
    format = models.CharField(max_length=4)

    class Meta:
        default_permissions = ()


class Event(models.Model):
    transfer = models.ForeignKey(Transfer, on_delete=models.PROTECT, related_name="events")
    actor = models.CharField(max_length=128)
    action = models.CharField(max_length=24)
    revision = models.PositiveIntegerField()
    snapshot = models.JSONField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ["-created", "-id"]
