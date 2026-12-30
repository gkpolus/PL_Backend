from django.db import migrations, models


def seed_home_slides(apps, schema_editor):
    HomeSlide = apps.get_model('pages', 'HomeSlide')
    if HomeSlide.objects.exists():
        return
    HomeSlide.objects.create(
        title='Стройматериалы',
        title_accent='оптом с НДС',
        text='Пришлите смету. Рассчитаем стоимость материалов и доставки на объект.',
        fallback_art='depot',
        btn1_label='Рассчитать по смете',
        btn1_url='#estimate',
        btn1_visible=True,
        btn1_style='primary',
        btn2_label='Открыть каталог',
        btn2_url='/catalog',
        btn2_visible=True,
        btn2_style='alt',
        position=0,
        is_published=True,
    )
    HomeSlide.objects.create(
        title='Сколько нужно',
        title_accent='материалов?',
        text='Выберите один из 18 калькуляторов и составьте список закупки для своего объекта.',
        fallback_art='calculators',
        btn1_label='Все калькуляторы →',
        btn1_url='/count',
        btn1_visible=True,
        btn1_style='primary',
        btn2_label='Каркасный дом',
        btn2_url='/count',
        btn2_visible=True,
        btn2_style='alt',
        position=1,
        is_published=True,
    )


def unseed_home_slides(apps, schema_editor):
    HomeSlide = apps.get_model('pages', 'HomeSlide')
    HomeSlide.objects.filter(
        title__in=['Стройматериалы', 'Сколько нужно'],
        image__isnull=True,
    ).delete()
    HomeSlide.objects.filter(
        title__in=['Стройматериалы', 'Сколько нужно'],
        image='',
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0011_achievement'),
    ]

    operations = [
        migrations.CreateModel(
            name='HomeSlide',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=255, verbose_name='Заголовок')),
                ('title_accent', models.CharField(blank=True, default='', max_length=255, verbose_name='Акцент в заголовке')),
                ('text', models.TextField(blank=True, default='', verbose_name='Текст')),
                ('image', models.ImageField(blank=True, null=True, upload_to='home_slides/%Y/%m/%d/', verbose_name='Картинка')),
                ('fallback_art', models.CharField(choices=[('none', 'Без иллюстрации'), ('depot', 'Склад'), ('calculators', 'Калькуляторы')], default='none', max_length=32, verbose_name='Иллюстрация, пока нет картинки')),
                ('btn1_label', models.CharField(blank=True, default='', max_length=120, verbose_name='Кнопка 1: текст')),
                ('btn1_url', models.CharField(blank=True, default='', max_length=500, verbose_name='Кнопка 1: ссылка')),
                ('btn1_visible', models.BooleanField(default=True, verbose_name='Кнопка 1: показывать')),
                ('btn1_style', models.CharField(choices=[('primary', 'Основная'), ('alt', 'Контурная')], default='primary', max_length=16, verbose_name='Кнопка 1: стиль')),
                ('btn2_label', models.CharField(blank=True, default='', max_length=120, verbose_name='Кнопка 2: текст')),
                ('btn2_url', models.CharField(blank=True, default='', max_length=500, verbose_name='Кнопка 2: ссылка')),
                ('btn2_visible', models.BooleanField(default=True, verbose_name='Кнопка 2: показывать')),
                ('btn2_style', models.CharField(choices=[('primary', 'Основная'), ('alt', 'Контурная')], default='alt', max_length=16, verbose_name='Кнопка 2: стиль')),
                ('position', models.PositiveIntegerField(default=0, verbose_name='Позиция')),
                ('is_published', models.BooleanField(default=True, verbose_name='Опубликовано')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Слайд главной',
                'verbose_name_plural': 'Слайды главной',
                'ordering': ['position', 'id'],
            },
        ),
        migrations.RunPython(seed_home_slides, unseed_home_slides),
    ]
