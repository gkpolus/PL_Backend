from django.db import models

from products.models import Product


# Create your models here.

class FAQ(models.Model):
    question = models.CharField(max_length=255, verbose_name='Вопрос')
    answer = models.TextField(verbose_name='Ответ')
    FL = 'FL'
    UL = 'UL'

    TYPE = [
        (FL, 'Физическое лицо'),
        (UL, 'Юридическое лицо')
    ]

    faqs_type = models.CharField(max_length=2, choices=TYPE, default=FL, verbose_name='Тип вопроса')

    def __str__(self):
        return self.question
    class Meta:
        verbose_name = 'Часто задаваемый вопрос'
        verbose_name_plural = 'Часто задаваемые вопросы'


class FAQItem(models.Model):
    question = models.CharField(max_length=255, verbose_name='Вопрос')
    answer = models.TextField(verbose_name='Ответ')
    item = models.ForeignKey(Product, on_delete=models.CASCADE, blank=True, null=True, related_name='faq')

    def __str__(self):
        return self.question

    class Meta:
        verbose_name = 'Часто задаваемый вопрос'
        verbose_name_plural = 'Часто задаваемые вопросы'