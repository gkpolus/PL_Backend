from django.db import models


class Vacancy(models.Model):
    EMPLOYMENT_FULL = 'полная'
    EMPLOYMENT_PART = 'частичная'
    EMPLOYMENT_PROJECT = 'проект'
    EMPLOYMENT_INTERN = 'стажировка'
    EMPLOYMENT_CHOICES = [
        (EMPLOYMENT_FULL, 'Полная'),
        (EMPLOYMENT_PART, 'Частичная'),
        (EMPLOYMENT_PROJECT, 'Проект'),
        (EMPLOYMENT_INTERN, 'Стажировка'),
    ]

    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    city = models.CharField(max_length=255, blank=True, null=True)
    salary_from = models.PositiveIntegerField(blank=True, null=True)
    salary_to = models.PositiveIntegerField(blank=True, null=True)
    employment_type = models.CharField(
        max_length=32,
        choices=EMPLOYMENT_CHOICES,
        default=EMPLOYMENT_FULL,
    )
    short_description = models.TextField(blank=True, null=True)
    content = models.JSONField(default=dict)  # Editor.js JSON
    is_published = models.BooleanField(default=False, verbose_name='Опубликовано')
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')
    created_at = models.DateTimeField(auto_now_add=True)
    image = models.ImageField(upload_to='images/%Y/%m/%d/', blank=True, null=True)
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)

    class Meta:
        ordering = ['position', '-created_at']
        verbose_name = 'Вакансия'
        verbose_name_plural = 'Вакансии'

    def __str__(self):
        return self.title


class VacancyApplication(models.Model):
    STATUS_CHOICES = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан'),
    ]

    vacancy = models.ForeignKey(
        Vacancy,
        on_delete=models.CASCADE,
        related_name='applications',
    )
    user_name = models.CharField(max_length=249, blank=True, null=True)
    phone = models.CharField(max_length=200, blank=True, null=True)
    email = models.CharField(max_length=200, blank=True, null=True)
    text = models.TextField(blank=True, null=True)
    resume = models.FileField(upload_to='vacancy_resumes/%Y/%m/%d/', blank=True, null=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='новый')
    creation_date = models.DateTimeField(auto_now_add=True)
    page = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['-creation_date']
        verbose_name = 'Отклик на вакансию'
        verbose_name_plural = 'Отклики на вакансии'

    def __str__(self):
        return f'{self.user_name or self.phone or self.email} → {self.vacancy_id}'
