from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class OwnerAssessment(models.Model):
    class Decision(models.TextChoices):
        PENDING = "pending", "En attente"
        APPROVED = "approved", "Accordé"
        DECLINED = "declined", "Refusé"

    application = models.OneToOneField(
        "applications.Application",
        on_delete=models.CASCADE,
        related_name="owner_assessment",
    )
    score = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    rank = models.PositiveIntegerField(null=True, blank=True)
    decision = models.CharField(max_length=12, choices=Decision.choices, default=Decision.PENDING)
    note = models.TextField(blank=True)

    def __str__(self):
        return f"Évaluation owner · {self.application.reference}"


class StartupProject(models.Model):
    application = models.OneToOneField(
        "applications.Application", on_delete=models.CASCADE, related_name="startup_project"
    )
    name = models.CharField(max_length=160)
    sector = models.CharField(max_length=80)
    description = models.TextField()
    requested_amount = models.DecimalField(
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(requested_amount__gt=0), name="startup_amount_positive"
            )
        ]
