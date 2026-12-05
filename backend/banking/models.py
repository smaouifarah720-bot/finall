from django.db import models


class AccountOpening(models.Model):
    class Status(models.TextChoices):
        NOT_STARTED = "not_started", "Non démarré"
        OPENING = "opening", "Ouverture en cours"
        CREATED = "created", "Créé"
        DECLINED = "declined", "Non ouvert"

    application = models.OneToOneField(
        "applications.Application",
        on_delete=models.CASCADE,
        related_name="account_opening",
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NOT_STARTED)
    account_reference = models.CharField(max_length=80, blank=True)
    opened_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True)

    def __str__(self):
        return f"Compte · {self.application.reference}"