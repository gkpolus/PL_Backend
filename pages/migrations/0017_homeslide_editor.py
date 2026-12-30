from django.db import migrations, models

BRAND = '#cc1836'
LEGACY_FIELDS = [
    f'btn{n}_{name}' for n in (1, 2) for name in ('label', 'url', 'visible', 'style')
]


def forwards(apps, schema_editor):
    HomeSlide = apps.get_model('pages', 'HomeSlide')
    for slide in HomeSlide.objects.all():
        buttons = []
        for n in (1, 2):
            label = getattr(slide, f'btn{n}_label')
            if not label or not getattr(slide, f'btn{n}_visible'):
                continue
            buttons.append({
                'label': label,
                'url': getattr(slide, f'btn{n}_url'),
                'color': BRAND if getattr(slide, f'btn{n}_style') == 'primary' else '',
            })
        slide.buttons = buttons
        slide.save(update_fields=['buttons'])

    if HomeSlide.objects.filter(placement='promo').exists():
        return
    HomeSlide.objects.create(
        placement='promo',
        theme='red',
        title='Скидка при регистрации',
        fallback_art='ticket',
        buttons=[{'label': 'Условия →', 'url': '/sales', 'color': ''}],
        position=0,
    )
    HomeSlide.objects.create(
        placement='promo',
        theme='light',
        title='Двери',
        title_accent='FERRONI',
        fallback_art='doors',
        buttons=[{
            'label': 'Смотреть →',
            'url': '/catalog/dveri-i-okna/dveri/dveri-vhodnye-metallicheskie/',
            'color': '',
        }],
        position=1,
    )


def backwards(apps, schema_editor):
    HomeSlide = apps.get_model('pages', 'HomeSlide')
    HomeSlide.objects.filter(placement='promo').delete()
    for slide in HomeSlide.objects.all():
        buttons = slide.buttons or []
        for n in (1, 2):
            button = buttons[n - 1] if len(buttons) >= n else {}
            setattr(slide, f'btn{n}_label', button.get('label', ''))
            setattr(slide, f'btn{n}_url', button.get('url', ''))
            setattr(slide, f'btn{n}_visible', bool(button))
            setattr(slide, f'btn{n}_style', 'primary' if button.get('color') else 'alt')
        if slide.fallback_art not in ('none', 'depot', 'calculators'):
            slide.fallback_art = 'none'
        slide.save()


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0016_homeslide_calculator_links'),
    ]

    operations = [
        migrations.AddField(
            model_name='homeslide',
            name='placement',
            field=models.CharField(choices=[('main', 'Большой баннер (слева)'), ('promo', 'Боковой баннер (справа)')], db_index=True, default='main', max_length=16, verbose_name='Место на главной'),
        ),
        migrations.AddField(
            model_name='homeslide',
            name='image_fit',
            field=models.CharField(choices=[('side', 'Справа от текста'), ('cover', 'Фоном на весь баннер')], default='side', max_length=16, verbose_name='Расположение картинки'),
        ),
        migrations.AddField(
            model_name='homeslide',
            name='theme',
            field=models.CharField(choices=[('light', 'Светлый'), ('red', 'Красный')], default='light', max_length=16, verbose_name='Фон бокового баннера'),
        ),
        migrations.AddField(
            model_name='homeslide',
            name='buttons',
            field=models.JSONField(blank=True, default=list, help_text='Список вида [{"label": "Каталог", "url": "/catalog", "color": "#cc1836"}]. Пустой color — кнопка без цвета.', verbose_name='Кнопки'),
        ),
        migrations.AlterField(
            model_name='homeslide',
            name='fallback_art',
            field=models.CharField(choices=[('none', 'Без иллюстрации'), ('depot', 'Склад'), ('calculators', 'Калькуляторы'), ('ticket', 'Купон со скидкой'), ('doors', 'Дверь FERRONI')], default='none', max_length=32, verbose_name='Иллюстрация, пока нет картинки'),
        ),
        migrations.RunPython(forwards, backwards),
        *[migrations.RemoveField(model_name='homeslide', name=name) for name in LEGACY_FIELDS],
    ]
