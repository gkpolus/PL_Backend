from django.db import models

# Create your models here.

class index_seo(models.Model):
    text = models.TextField()
    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    class Meta:
        verbose_name = "SEO текст главной страницы"
        verbose_name_plural = "SEO текст главной страницы"

    def save(self, *args, **kwargs):
        # Удаляем все существующие записи перед сохранением новой
        index_seo.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)

class contacts(models.Model):
    phone = models.CharField(max_length=240, blank=True, null=True)
    email = models.CharField(max_length=240, blank=True, null=True)
    whatsapp = models.CharField(max_length=240, blank=True, null=True)
    telegram = models.CharField(max_length=240, blank=True, null=True)
    max = models.CharField(max_length=240, blank=True, null=True)
    vk = models.CharField(max_length=240, blank=True, null=True)
    ul_address = models.TextField(max_length=240, blank=True, null=True)
    delivery_address = models.TextField(max_length=240, blank=True, null=True)
    address_sklad = models.TextField(max_length=240, blank=True, null=True)
    address_office = models.TextField(max_length=240, blank=True, null=True)

    def save(self, *args, **kwargs):
        # Удаляем все существующие записи перед сохранением новой
        contacts.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)


class why_go(models.Model):
    auto = models.TextField(max_length=240, blank=True, null=True)
    bus = models.TextField(max_length=240, blank=True, null=True)

    auto_office = models.TextField(max_length=240, blank=True, null=True)
    bus_office = models.TextField(max_length=240, blank=True, null=True)
    def save(self, *args, **kwargs):
        # Удаляем все существующие записи перед сохранением новой
        why_go.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)


class delivery(models.Model):
    delivery_table = models.JSONField(blank=True, null=True)
    content = models.JSONField(blank=True, null=True)


class why_pay(models.Model):
    private_content = models.JSONField(blank=True, null=True)
    legal_content = models.JSONField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    class Meta:
        verbose_name = "Как купить"
        verbose_name_plural = "Как купить"

    def save(self, *args, **kwargs):
        # Удаляем все существующие записи перед сохранением новой
        why_pay.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)


class payment_method_block(models.Model):
    AUDIENCE_PRIVATE = "private"
    AUDIENCE_LEGAL = "legal"
    AUDIENCE_CHOICES = (
        (AUDIENCE_PRIVATE, "Для частных лиц"),
        (AUDIENCE_LEGAL, "Для юридических лиц"),
    )

    audience = models.CharField(max_length=20, choices=AUDIENCE_CHOICES)
    title = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to="pages/payment/", blank=True, null=True)
    position = models.PositiveIntegerField(default=0)

    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    class Meta:
        verbose_name = "Способ оплаты (блок)"
        verbose_name_plural = "Способы оплаты (блоки)"
        ordering = ["audience", "position", "id"]


class payment_page(models.Model):
    private_content = models.JSONField(blank=True, null=True)
    legal_content = models.JSONField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    class Meta:
        verbose_name = "Оплата (страница)"
        verbose_name_plural = "Оплата (страница)"

    def save(self, *args, **kwargs):
        payment_page.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)


class garantiya(models.Model):
    content = models.JSONField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    class Meta:
        verbose_name = "Гарантия и возврат"
        verbose_name_plural = "Гарантия и возврат"

    def save(self, *args, **kwargs):
        garantiya.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)


class wholesale(models.Model):
    content = models.JSONField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    class Meta:
        verbose_name = "Оптовикам"
        verbose_name_plural = "Оптовикам"

    def save(self, *args, **kwargs):
        wholesale.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)


class builders(models.Model):
    content = models.JSONField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    class Meta:
        verbose_name = "Строителям"
        verbose_name_plural = "Строителям"

    def save(self, *args, **kwargs):
        builders.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)


class partner(models.Model):
    content = models.JSONField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    class Meta:
        verbose_name = "Стань нашим партнёром"
        verbose_name_plural = "Стань нашим партнёром"

    def save(self, *args, **kwargs):
        partner.objects.exclude(pk=self.pk).delete()
        super().save(*args, **kwargs)


class Achievement(models.Model):
    KIND_ACHIEVEMENT = 'achievement'
    KIND_THANKS = 'thanks'
    KIND_CHOICES = [
        (KIND_ACHIEVEMENT, 'Достижение / грамота'),
        (KIND_THANKS, 'Благодарность'),
    ]

    title = models.CharField(max_length=255, verbose_name='Название')
    kind = models.CharField(
        max_length=32,
        choices=KIND_CHOICES,
        default=KIND_ACHIEVEMENT,
        verbose_name='Тип',
    )
    file = models.FileField(
        upload_to='achievements/%Y/%m/%d/',
        blank=True,
        null=True,
        verbose_name='Файл (PDF/изображение)',
    )
    image = models.ImageField(
        upload_to='achievements/previews/%Y/%m/%d/',
        blank=True,
        null=True,
        verbose_name='Превью',
    )
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция')
    is_published = models.BooleanField(default=True, verbose_name='Опубликовано')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['position', '-created_at']
        verbose_name = 'Достижение / благодарность'
        verbose_name_plural = 'Достижения и благодарности'

    def __str__(self):
        return self.title


class HomeSlide(models.Model):
    PLACEMENT_MAIN = 'main'
    PLACEMENT_PROMO = 'promo'
    PLACEMENT_CHOICES = (
        (PLACEMENT_MAIN, 'Большой баннер (слева)'),
        (PLACEMENT_PROMO, 'Боковой баннер (справа)'),
    )
    THEME_LIGHT = 'light'
    THEME_RED = 'red'
    THEME_CHOICES = (
        (THEME_LIGHT, 'Светлый'),
        (THEME_RED, 'Красный'),
    )
    FIT_SIDE = 'side'
    FIT_COVER = 'cover'
    FIT_CHOICES = (
        (FIT_SIDE, 'Справа от текста'),
        (FIT_COVER, 'Фоном на весь баннер'),
    )
    ART_NONE = 'none'
    ART_DEPOT = 'depot'
    ART_CALCULATORS = 'calculators'
    ART_TICKET = 'ticket'
    ART_DOORS = 'doors'
    ART_CHOICES = (
        (ART_NONE, 'Без иллюстрации'),
        (ART_DEPOT, 'Склад'),
        (ART_CALCULATORS, 'Калькуляторы'),
        (ART_TICKET, 'Купон со скидкой'),
        (ART_DOORS, 'Дверь FERRONI'),
    )

    placement = models.CharField(
        max_length=16,
        choices=PLACEMENT_CHOICES,
        default=PLACEMENT_MAIN,
        db_index=True,
        verbose_name='Место на главной',
    )
    title = models.CharField(max_length=255, verbose_name='Заголовок')
    title_accent = models.CharField(
        max_length=255,
        blank=True,
        default='',
        verbose_name='Акцент в заголовке',
    )
    text = models.TextField(blank=True, default='', verbose_name='Текст')
    image = models.ImageField(
        upload_to='home_slides/%Y/%m/%d/',
        blank=True,
        null=True,
        verbose_name='Картинка',
    )
    image_fit = models.CharField(
        max_length=16,
        choices=FIT_CHOICES,
        default=FIT_SIDE,
        verbose_name='Расположение картинки',
    )
    theme = models.CharField(
        max_length=16,
        choices=THEME_CHOICES,
        default=THEME_LIGHT,
        verbose_name='Фон бокового баннера',
    )
    fallback_art = models.CharField(
        max_length=32,
        choices=ART_CHOICES,
        default=ART_NONE,
        verbose_name='Иллюстрация, пока нет картинки',
    )
    buttons = models.JSONField(
        default=list,
        blank=True,
        verbose_name='Кнопки',
        help_text='Список вида [{"label": "Каталог", "url": "/catalog", "color": "#cc1836"}]. '
                  'Пустой color — кнопка без цвета.',
    )
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция')
    is_published = models.BooleanField(default=True, verbose_name='Опубликовано')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['position', 'id']
        verbose_name = 'Слайд главной'
        verbose_name_plural = 'Слайды главной'

    def clean(self):
        from django.core.exceptions import ValidationError
        from pages.home_slides import clean_buttons
        try:
            self.buttons = clean_buttons(self.buttons)
        except ValueError as exc:
            raise ValidationError({'buttons': str(exc)})

    def __str__(self):
        return self.title


class SiteScript(models.Model):
    PLACEMENT_HEAD = 'head'
    PLACEMENT_BODY_END = 'body_end'
    PLACEMENT_CHOICES = (
        (PLACEMENT_HEAD, 'В head'),
        (PLACEMENT_BODY_END, 'В конец body'),
    )

    title = models.CharField(max_length=255, verbose_name='Название')
    code = models.TextField(verbose_name='Код')
    placement = models.CharField(
        max_length=16,
        choices=PLACEMENT_CHOICES,
        default=PLACEMENT_HEAD,
        verbose_name='Место вставки',
    )
    is_enabled = models.BooleanField(default=True, verbose_name='Включён')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='Порядок')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = 'Скрипт сайта'
        verbose_name_plural = 'Скрипты сайта'

    def __str__(self):
        return self.title
