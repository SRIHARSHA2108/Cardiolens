from django.db import models


class ClinicianFeedback(models.Model):
    REVIEW_CHOICES = [("confirmed", "Confirmed"), ("corrected", "Corrected")]
    created_at = models.DateTimeField(auto_now_add=True)
    reviewer = models.CharField(max_length=120)
    source_filename = models.CharField(max_length=255, blank=True)
    signal_fingerprint = models.CharField(max_length=64, blank=True, db_index=True)
    model_version = models.CharField(max_length=80, default="signal-baseline-v1")
    predicted_label = models.CharField(max_length=120)
    review_status = models.CharField(max_length=20, choices=REVIEW_CHOICES)
    corrected_label = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    used_for_training = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
