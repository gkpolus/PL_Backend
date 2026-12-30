from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('products', '0047_favoritelist_and_list_fk'),
    ]

    operations = [
        migrations.CreateModel(
            name='CharacteristicGroup',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=150, verbose_name='Название')),
                ('position', models.PositiveIntegerField(default=0, verbose_name='Порядок')),
            ],
            options={
                'verbose_name': 'Группа характеристик',
                'verbose_name_plural': 'Группы характеристик',
                'ordering': ['position', 'id'],
            },
        ),
        migrations.AddField(
            model_name='dynamicparameter',
            name='compare_direction',
            field=models.CharField(
                choices=[
                    ('none', 'Не сравнивать'),
                    ('higher', 'Больше лучше'),
                    ('lower', 'Меньше лучше'),
                ],
                default='none',
                max_length=10,
                verbose_name='Правило сравнения',
            ),
        ),
        migrations.AddField(
            model_name='dynamicparameter',
            name='group',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='parameters',
                to='products.characteristicgroup',
                verbose_name='Группа в сравнении',
            ),
        ),
        migrations.AddField(
            model_name='dynamicparameter',
            name='position',
            field=models.PositiveIntegerField(default=0, verbose_name='Порядок в сравнении'),
        ),
        migrations.AddField(
            model_name='dynamicparameter',
            name='show_in_compare',
            field=models.BooleanField(default=True, verbose_name='Показывать в сравнении'),
        ),
        migrations.CreateModel(
            name='CompareItem',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('position', models.PositiveIntegerField(default=0, verbose_name='Порядок')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Добавлено')),
                ('category', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='compare_items',
                    to='products.category',
                    verbose_name='Категория',
                )),
                ('product', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='compare_items',
                    to='products.product',
                    verbose_name='Товар',
                )),
                ('user', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='compare_items',
                    to=settings.AUTH_USER_MODEL,
                    verbose_name='Пользователь',
                )),
            ],
            options={
                'verbose_name': 'Товар в сравнении',
                'verbose_name_plural': 'Сравнение товаров',
                'ordering': ['position', 'id'],
            },
        ),
        migrations.AddConstraint(
            model_name='compareitem',
            constraint=models.UniqueConstraint(
                fields=('user', 'product'),
                name='products_compareitem_unique_user_product',
            ),
        ),
    ]
