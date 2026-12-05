from functools import partial
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import close_old_connections, connections, transaction
from django.utils import timezone

from config.background import executor

from .models import ApplicationNotification


logger = logging.getLogger(__name__)
Channel = ApplicationNotification.Channel
DeliveryStatus = ApplicationNotification.DeliveryStatus


def notify_status_change(event, status_label):
    application = event.application
    if not application.user_id:
        return
    shared = {
        "application": application,
        "recipient": application.user,
        "event_key": event.new_status,
    }
    ApplicationNotification.objects.get_or_create(
        event=event, channel=Channel.IN_APP,
        defaults={
            **shared,
            "title": status_label,
            "message": f"Votre dossier est passé au statut « {status_label} ».",
            "delivery_status": DeliveryStatus.SENT,
            "sent_at": timezone.now(),
        },
    )
    if settings.NOTIFICATION_EMAIL_ENABLED and application.user.is_active and application.user.email:
        email, created = ApplicationNotification.objects.get_or_create(
            event=event, channel=Channel.EMAIL,
            defaults={
                **shared,
                "title": "Mise à jour de votre dossier baweba",
                "message": "Connectez-vous à votre espace baweba pour consulter la mise à jour.",
            },
        )
        if created:
            transaction.on_commit(partial(executor.submit, deliver_in_worker, email.pk), robust=True)


def deliver_email(notification_id):
    notifications = ApplicationNotification.objects.filter(
        pk=notification_id, event__isnull=False, channel=Channel.EMAIL,
    )
    claimed = notifications.filter(
        delivery_status__in=[DeliveryStatus.QUEUED, DeliveryStatus.FAILED]
    ).update(delivery_status=DeliveryStatus.SENDING)
    if not claimed:
        return False

    notification = notifications.select_related("recipient").first()
    if notification is None:
        return False
    recipient = notification.recipient
    try:
        sent = bool(recipient and recipient.is_active and recipient.email and send_mail(
            notification.title, notification.message, settings.DEFAULT_FROM_EMAIL, [recipient.email],
        ))
    except Exception:
        logger.warning("Échec de l’envoi de la notification %s.", notification_id)
        sent = False

    notifications.update(
        delivery_status=DeliveryStatus.SENT if sent else DeliveryStatus.FAILED,
        sent_at=timezone.now() if sent else None,
    )
    return sent


def deliver_in_worker(notification_id):
    close_old_connections()
    try:
        deliver_email(notification_id)
    except Exception:
        logger.error("Traitement interrompu pour la notification %s.", notification_id)
    finally:
        connections.close_all()
