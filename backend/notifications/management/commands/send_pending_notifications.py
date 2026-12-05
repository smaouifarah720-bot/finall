from django.core.management.base import BaseCommand

from notifications.models import ApplicationNotification
from notifications.services import deliver_email


class Command(BaseCommand):
    help = "Envoie les notifications e-mail en attente ou précédemment en échec."

    def handle(self, *args, **options):
        pending = ApplicationNotification.objects.filter(
            event__isnull=False,
            channel=ApplicationNotification.Channel.EMAIL,
            delivery_status__in=[
                ApplicationNotification.DeliveryStatus.QUEUED, ApplicationNotification.DeliveryStatus.FAILED,
            ],
        ).order_by("pk")
        attempts = list(pending.values_list("pk", flat=True))
        sent = sum(deliver_email(notification_id) for notification_id in attempts)
        self.stdout.write(f"{sent} e-mail(s) envoyé(s) sur {len(attempts)} notification(s) sélectionnée(s).")
