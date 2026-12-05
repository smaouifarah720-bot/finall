from django.core.management.base import BaseCommand

from applications.models import Application
from applications.services.analysis import analyze_application


class Command(BaseCommand):
    help = "Relance l’analyse des CV des dossiers encore au statut soumis."

    def handle(self, *args, **options):
        pending = Application.objects.filter(status=Application.Status.SUBMITTED).exclude(cv="")
        for application_id in list(pending.values_list("pk", flat=True)):
            analyze_application(application_id)
