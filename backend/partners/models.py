from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


def validate_partner_domains(domains):
    if not isinstance(domains, list) or any(
        not isinstance(domain, str) or not domain.strip() or len(domain) > 80 for domain in domains
    ):
        raise ValidationError("Saisissez une liste de domaines valides.")


class Partner(models.Model):
    name = models.CharField(max_length=160, unique=True)
    domain = models.CharField(max_length=80, blank=True)
    domains = models.JSONField(default=list, blank=True, validators=[validate_partner_domains])
    contact_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_partners",
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class PartnerAssignment(models.Model):
    class Decision(models.TextChoices):
        PENDING = "pending", "En attente"
        ACCEPTED = "accepted", "Accepté"
        DECLINED = "declined", "Refusé"

    application = models.OneToOneField(
        "applications.Application",
        on_delete=models.CASCADE,
        related_name="partner_assignment",
    )
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, null=True, blank=True, related_name="assignments"
    )
    assigned_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="partner_assignments",
    )
    decision = models.CharField(max_length=12, choices=Decision.choices, default=Decision.PENDING)
    assigned_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True)

    def __str__(self):
        return f"Affectation · {self.application.reference}"
