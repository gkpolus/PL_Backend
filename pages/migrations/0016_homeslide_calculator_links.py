from django.db import migrations
from django.db.models import Q

OLD = ['/count', '/count/']
HUB = '/kalkulyatory/'
FRAME = '/kalkulyatory/karkasnyy-dom/'


def calculator_slides(apps):
    HomeSlide = apps.get_model('pages', 'HomeSlide')
    return HomeSlide.objects.filter(Q(fallback_art='calculators') | Q(title='Сколько нужно'))


def forwards(apps, schema_editor):
    slides = calculator_slides(apps)
    slides.filter(btn1_url__in=OLD).update(btn1_url=HUB)
    slides.filter(btn2_url__in=OLD, btn2_label__icontains='Каркасный дом').update(btn2_url=FRAME)
    slides.filter(btn2_url__in=OLD).update(btn2_url=HUB)


def backwards(apps, schema_editor):
    slides = calculator_slides(apps)
    slides.filter(btn1_url=HUB).update(btn1_url='/count')
    slides.filter(btn2_url__in=[HUB, FRAME]).update(btn2_url='/count')


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0015_seed_site_scripts'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
