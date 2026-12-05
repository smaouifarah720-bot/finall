from django.conf import settings
from django.db import models


class ApplicationNotification(models.Model):
    class Channel(models.TextChoices):
        IN_APP = "in_app", "Dans l’application"
        EMAIL = "email", "E-mail"
        SMS = "sms", "SMS"

    class DeliveryStatus(models.TextChoices):
        QUEUED = "queued", "En attente"
        SENDING = "sending", "En cours d’envoi"
        SENT = "sent", "Envoyée"
        FAILED = "failed", "Échec"

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="application_notifications",
        null=True,
        blank=True,
    )
    event = models.ForeignKey(
        "workflow.ApplicationEvent",
        on_delete=models.CASCADE,
        related_name="notifications",
        null=True,
        blank=True,
    )
    event_key = models.CharField(max_length=80)
    title = models.CharField(max_length=160, blank=True)
    message = models.TextField(blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    channel = models.CharField(max_length=12, choices=Channel.choices)
    delivery_status = models.CharField(
        max_length=12, choices=DeliveryStatus.choices, default=DeliveryStatus.QUEUED
    )
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "applications_applicationnotification"
        constraints = [
            models.UniqueConstraint(fields=["event", "channel"], name="unique_notification_event_channel")
        ]
        indexes = [
            models.Index(fields=["recipient", "channel", "-created_at"], name="notification_inbox_idx")
        ]
