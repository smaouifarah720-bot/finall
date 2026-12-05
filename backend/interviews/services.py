from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404

from applications.models import Application
from banking.services import open_simulated_account
from partners.models import PartnerAssignment
from partners.services import lock_assigned_application
from workflow.services import transition_application

from .models import Interview


Status = Application.Status


@transaction.atomic
def schedule_interview(*, application_id, actor, scheduled_at, location):
    application, assignment = lock_assigned_application(application_id, actor)
    if assignment.decision != PartnerAssignment.Decision.ACCEPTED or application.status not in {
        Status.PARTNER_ACCEPTED, Status.INTERVIEW_SCHEDULED,
    }:
        raise ValidationError({"application": "La société doit retenir le dossier avant de planifier l’entretien."})

    interview, _ = Interview.objects.get_or_create(application=application)
    if interview.partner_id and interview.partner_id != assignment.partner_id:
        raise ValidationError({"application": "Cet entretien appartient à une autre société."})
    if interview.status not in {Interview.Status.NOT_SCHEDULED, Interview.Status.SCHEDULED}:
        raise ValidationError({"application": "Un entretien terminé ne peut plus être replanifié."})
    if (
        interview.status == Interview.Status.SCHEDULED
        and interview.scheduled_at == scheduled_at and interview.location == location
    ):
        return interview, False
    if scheduled_at <= timezone.now():
        raise ValidationError({"scheduled_at": "La date et l’heure doivent être dans le futur."})

    first_schedule = interview.status == Interview.Status.NOT_SCHEDULED
    interview.partner_id = assignment.partner_id
    interview.scheduled_at = scheduled_at
    interview.location = location
    interview.status = Interview.Status.SCHEDULED
    interview.save(update_fields=["partner", "scheduled_at", "location", "status"])
    transition_application(application, status=Status.INTERVIEW_SCHEDULED, actor=actor)
    return interview, first_schedule


@transaction.atomic
def record_interview_outcome(*, interview, actor, outcome, note):
    application, assignment = lock_assigned_application(interview.application_id, actor)
    interview = get_object_or_404(Interview, pk=interview.pk, application=application)
    if assignment.decision != PartnerAssignment.Decision.ACCEPTED:
        raise ValidationError({"outcome": "La société doit avoir retenu ce dossier."})
    if interview.partner_id and interview.partner_id != assignment.partner_id:
        raise ValidationError({"application": "Cet entretien appartient à une autre société."})
    if interview.status == outcome:
        if outcome == Interview.Status.FAVORABLE and application.status == Status.ACCEPTED:
            open_simulated_account(application, actor=actor)
        return interview

    if application.status not in {Status.INTERVIEW_SCHEDULED, Status.INTERVIEW_COMPLETE} or interview.status not in {
        Interview.Status.SCHEDULED, Interview.Status.COMPLETED,
    }:
        raise ValidationError({"outcome": "Un entretien planifié et sans résultat définitif est requis."})
    if not interview.scheduled_at or interview.scheduled_at > timezone.now():
        raise ValidationError({"outcome": "Le résultat peut être saisi à partir de l’heure de l’entretien."})

    favorable = outcome == Interview.Status.FAVORABLE
    transition_application(
        application, status=Status.ACCEPTED if favorable else Status.REJECTED, actor=actor, note=note
    )
    interview.partner_id = assignment.partner_id
    interview.status = outcome
    interview.note = note
    interview.save(update_fields=["partner", "status", "note"])
    if favorable:
        open_simulated_account(application, actor=actor)
    return interview
