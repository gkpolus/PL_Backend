from django.db import models

from users.models import CustomUser


# Create your models here.

class UserReview(models.Model):
    """
    Модель для отзывов пользователей.
    """
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, verbose_name='Пользователь')
    text = models.TextField(verbose_name='Текст отзыва')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата публикации')
    is_published = models.BooleanField(default=False, verbose_name='Опубликован')
    image = models.ImageField(upload_to='reviews/%Y/%m/%d/', blank=True, null=True)
    def __str__(self):
        return f"Отзыв от {self.user.email} - {'Опубликован' if self.is_published else 'Не опубликован'}"
    class Meta:
        verbose_name = 'Отзыв пользователя'
        verbose_name_plural = 'Отзывы пользователей'