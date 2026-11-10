import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("netbox_naming", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="namingconvention",
            name="number_start",
            field=models.PositiveIntegerField(
                blank=True,
                default=1,
                help_text="Only meaningful for numbered conventions",
                validators=[django.core.validators.MinValueValidator(1)],
            ),
        ),
        migrations.AddField(
            model_name="namingconvention",
            name="number_step",
            field=models.PositiveIntegerField(
                blank=True,
                default=1,
                help_text="Only meaningful for numbered conventions",
                validators=[django.core.validators.MinValueValidator(1)],
            ),
        ),
    ]
