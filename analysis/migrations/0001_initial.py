from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="ClinicianFeedback",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("reviewer", models.CharField(max_length=120)),
                ("source_filename", models.CharField(blank=True, max_length=255)),
                ("signal_fingerprint", models.CharField(blank=True, db_index=True, max_length=64)),
                ("model_version", models.CharField(default="signal-baseline-v1", max_length=80)),
                ("predicted_label", models.CharField(max_length=120)),
                ("review_status", models.CharField(choices=[("confirmed", "Confirmed"), ("corrected", "Corrected")], max_length=20)),
                ("corrected_label", models.CharField(blank=True, max_length=120)),
                ("notes", models.TextField(blank=True)),
                ("used_for_training", models.BooleanField(default=False)),
            ],
            options={"ordering": ["-created_at"]},
        )
    ]
