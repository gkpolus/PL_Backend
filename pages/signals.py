from django.db.models.signals import pre_save
from django.dispatch import receiver
from .models import index_seo

@receiver(pre_save, sender=index_seo)
def limit_index_seo_instances(sender, instance, **kwargs):
    # Удаляем старые записи при создании новой
    if not instance.pk:  # Только для новых записей
        index_seo.objects.all().delete()