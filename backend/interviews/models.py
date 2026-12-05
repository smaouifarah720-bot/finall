from django.db import models


class Interview(models.Model):
    class Status(models.TextChoices):
        NOT_SCHEDULED = "not_scheduled", "Non planifié"
        SCHEDULED = "scheduled", "Planifié"
        COMPLETED = "completed", "Réalisé"
        FAVORABLE = "favorable", "Avis favorable"
        UNFAVORABLE = "unfavorable", "Avis défavorable"

    application = models.OneToOneField(
        "applications.Application",
        on_delete=models.CASCADE,
        related_name="interview",
    )
    partner = models.ForeignKey(
        "partners.Partner", on_delete=models.PROTECT, related_name="interviews", null=True, blank=True
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NOT_SCHEDULED)
    location = models.CharField(max_length=240, blank=True)
    note = models.TextField(blank=True)

    def __str__(self):
        return f"Entretien · {self.application.reference}"
