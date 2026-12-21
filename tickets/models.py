from django.db import models

# Create your models here.

class TicketCalculationQuantityOfMaterials(models.Model):
    phone = models.CharField(max_length=200, verbose_name='Номер')
    email = models.CharField(max_length=200, verbose_name='Емейл')
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата заявки')
    text = models.TextField(blank=True, null=True)

    NW = 'NW'
    NP = 'NP'
    IP = 'IP'
    PC = 'PC'

    STATUS_TYPE = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан')
    ]

    status = models.CharField(max_length=12,choices=STATUS_TYPE, default='новый', verbose_name='Статус заявки')

    page = models.TextField(blank=True, null=True, verbose_name='Страница перехода')

    def __str__(self):
        return self.phone

    class Meta:
        verbose_name = 'Подбор материалов'
        verbose_name_plural = 'Подборы материалов'
class TicketFileTicketCalculationQuantityOfMaterials(models.Model):
    ticket = models.ForeignKey(TicketCalculationQuantityOfMaterials, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='ticket_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name


class TicketTender(models.Model):
    phone = models.CharField(max_length=200, verbose_name='Номер', blank=True, null=True)
    email = models.CharField(max_length=200, verbose_name='Емейл', blank=True, null=True)
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата заявки')
    text = models.TextField(blank=True, null=True)

    NW = 'NW'
    NP = 'NP'
    IP = 'IP'
    PC = 'PC'

    STATUS_TYPE = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан')
    ]

    status = models.CharField(max_length=12,choices=STATUS_TYPE, default='новый', verbose_name='Статус заявки')

    page = models.TextField(blank=True, null=True, verbose_name='Страница перехода')

    def __str__(self):
        return self.phone

    class Meta:
        verbose_name = 'Подбор материалов'
        verbose_name_plural = 'Подборы материалов'
class TicketFileTicketTender(models.Model):
    ticket = models.ForeignKey(TicketTender, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='ticket_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name


class SelectionAnalog(models.Model):
    phone = models.CharField(max_length=200, verbose_name='Номер', blank=True, null=True)
    email = models.CharField(max_length=200, verbose_name='Емейл', blank=True, null=True)
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата заявки')
    text = models.TextField(blank=True, null=True)

    NW = 'NW'
    NP = 'NP'
    IP = 'IP'
    PC = 'PC'

    STATUS_TYPE = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан')
    ]

    status = models.CharField(max_length=12,choices=STATUS_TYPE, default='новый', verbose_name='Статус заявки')

    page = models.TextField(blank=True, null=True, verbose_name='Страница перехода')

    def __str__(self):
        return self.phone

    class Meta:
        verbose_name = 'Подбор материалов'
        verbose_name_plural = 'Подборы материалов'
class TicketFileSelectionAnalog(models.Model):
    ticket = models.ForeignKey(SelectionAnalog, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='ticket_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name


class TicketWholesalePrices(models.Model):
    phone = models.CharField(max_length=200, verbose_name='Номер')
    email = models.CharField(max_length=200, verbose_name='Емейл')
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата заявки')
    text = models.TextField(blank=True, null=True)

    NW = 'NW'
    NP = 'NP'
    IP = 'IP'
    PC = 'PC'

    STATUS_TYPE = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан')
    ]

    status = models.CharField(max_length=12,choices=STATUS_TYPE, default='новый', verbose_name='Статус заявки')

    page = models.TextField(blank=True, null=True, verbose_name='Страница перехода')

    def __str__(self):
        return self.phone

    class Meta:
        verbose_name = 'Подбор материалов'
        verbose_name_plural = 'Подборы материалов'
class TicketFileTicketWholesalePrices(models.Model):
    ticket = models.ForeignKey(TicketWholesalePrices, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='ticket_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name


class TicketOptPriceItem(models.Model):
    phone = models.CharField(max_length=200, verbose_name='Номер')
    email = models.CharField(max_length=200, verbose_name='Емейл')
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата заявки')
    text = models.TextField(blank=True, null=True)
    inn = models.TextField(blank=True, null=True)

    NW = 'NW'
    NP = 'NP'
    IP = 'IP'
    PC = 'PC'

    STATUS_TYPE = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан')
    ]

    status = models.CharField(max_length=12,choices=STATUS_TYPE, default='новый', verbose_name='Статус заявки')

    page = models.TextField(blank=True, null=True, verbose_name='Страница перехода')

    def __str__(self):
        return self.phone

    class Meta:
        verbose_name = 'Запросы на оптовые цены'
        verbose_name_plural = 'Запрос на оптовые цены'
class TicketFileOptPriceItem(models.Model):
    ticket = models.ForeignKey(TicketOptPriceItem, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='ticket_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name


class TicketsCost(models.Model):
    phone = models.CharField(max_length=200, verbose_name='Номер', blank=True, null=True)
    email = models.CharField(max_length=200, verbose_name='Емейл', blank=True, null=True)
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата заявки')
    text = models.TextField(blank=True, null=True)
    inn = models.TextField(blank=True, null=True)

    NW = 'NW'
    NP = 'NP'
    IP = 'IP'
    PC = 'PC'

    STATUS_TYPE = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан')
    ]

    status = models.CharField(max_length=12,choices=STATUS_TYPE, default='новый', verbose_name='Статус заявки')

    page = models.TextField(blank=True, null=True, verbose_name='Страница перехода')

    def __str__(self):
        return self.phone

    class Meta:
        verbose_name = 'Запросы на оптовые цены'
        verbose_name_plural = 'Запрос на оптовые цены'
class TicketsCostFile(models.Model):
    ticket = models.ForeignKey(TicketsCost, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='ticket_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name



class TicketOptPriceList(models.Model):
    phone = models.CharField(max_length=200, verbose_name='Номер')
    email = models.CharField(max_length=200, verbose_name='Емейл')
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата заявки')
    text = models.TextField(blank=True, null=True)
    communication_method = models.CharField(max_length=240, blank=True, null=True)

    NW = 'NW'
    NP = 'NP'
    IP = 'IP'
    PC = 'PC'

    STATUS_TYPE = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан')
    ]

    status = models.CharField(max_length=12,choices=STATUS_TYPE, default='новый', verbose_name='Статус заявки')

    page = models.TextField(blank=True, null=True, verbose_name='Страница перехода')

    def __str__(self):
        return self.phone

    class Meta:
        verbose_name = 'Оптовый прайс-лист'
        verbose_name_plural = 'Оптовый прайс-лист'


class TicketFileTicketOptPriceList(models.Model):
    ticket = models.ForeignKey(TicketOptPriceList, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='ticket_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name

class TicketAll(models.Model):
    phone = models.CharField(max_length=200, verbose_name='Номер', blank=True, null=True)
    email = models.CharField(max_length=200, verbose_name='Емейл', blank=True, null=True)
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата заявки')
    text = models.TextField(blank=True, null=True)
    ticket_name = models.CharField(max_length=249, blank=True, null=True)
    communication_method = models.CharField(max_length=240, blank=True, null=True)
    user_name = models.CharField(max_length=249, blank=True, null=True)
    user_address = models.CharField(max_length=249, blank=True, null=True)
    inn = models.CharField(max_length=249, blank=True, null=True)

    NW = 'NW'
    NP = 'NP'
    IP = 'IP'
    PC = 'PC'

    STATUS_TYPE = [
        ('новый', 'новый'),
        ('не обработан', 'не обработан'),
        ('в обработке', 'в обработке'),
        ('обработан', 'обработан')
    ]

    status = models.CharField(max_length=12,choices=STATUS_TYPE, default='новый', verbose_name='Статус заявки')

    page = models.TextField(blank=True, null=True, verbose_name='Страница перехода')

    def __str__(self):
        return self.phone

    class Meta:
        verbose_name = 'Подбор материалов'
        verbose_name_plural = 'Подборы материалов'
class TicketFileTicketAll(models.Model):
    ticket = models.ForeignKey(TicketAll, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='ticket_files/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name
