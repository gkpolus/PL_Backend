from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0012_homeslide'),
    ]

    operations = [
        migrations.AddField(
            model_name='contacts',
            name='max',
            field=models.CharField(blank=True, max_length=240, null=True),
        ),
    ]
