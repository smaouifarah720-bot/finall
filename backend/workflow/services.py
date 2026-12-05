from django.core.exceptions import ValidationError
from django.db import transaction

from applications.models import Application
from notifications.services import notify_status_change
from .models import ApplicationEvent


Status = Application.Status
COMMON_TRANSITIONS = {
    Status.SUBMITTED: {Status.ANALYZED, Status.REVIEW},
    Status.REVIEW: {Status.ANALYZED},
    Status.ACCOUNT_OPENING: {Status.ACCOUNT_CREATED},
}
PROFILE_TRANSITIONS = {
    Application.ProfileType.OWNER: {
        Status.ANALYZED: {Status.OWNER_ASSESSMENT},
        Status.OWNER_ASSESSMENT: {Status.CREDIT_APPROVED, Status.CREDIT_DECLINED},
        Status.OWNER_CREDIT: {Status.CREDIT_APPROVED, Status.CREDIT_DECLINED},
        Status.CREDIT_APPROVED: {Status.ACCOUNT_CREATED},
    },
    Application.ProfileType.OTHER: {
        Status.ANALYZED: {Status.BANK_PENDING},
        Status.BANK_PENDING: {Status.PARTNER_ASSIGNMENT},
        Status.PARTNER_ASSIGNMENT: {Status.PARTNER_REVIEW},
        Status.PARTNER_REVIEW: {Status.PARTNER_ACCEPTED, Status.PARTNER_DECLINED},
        Status.PARTNER_ACCEPTED: {Status.INTERVIEW_SCHEDULED},
        Status.INTERVIEW_SCHEDULED: {Status.ACCEPTED, Status.REJECTED},
        Status.INTERVIEW_COMPLETE: {Status.ACCEPTED, Status.REJECTED},
        Status.ACCEPTED: {Status.ACCOUNT_CREATED},
    },
}


def _record_event(application, *, previous_status, status, actor=None, note=""):
    event = ApplicationEvent.objects.create(
        application=application,
        actor=actor,
        previous_status=previous_status,
        new_status=status,
        note=note[:240],
    )
    notify_status_change(event, Status(status).label)


@transaction.atomic
def record_submission(application, *, actor=None, note="Soumission initiale"):
    _record_event(application, previous_status="", status=Status.SUBMITTED, actor=actor, note=note)


@transaction.atomic
def transition_application(application, *, status, actor=None, note=""):
    current = Application.objects.select_for_update().get(pk=application.pk)
    previous_status = current.status
    if status not in Status.values:
        raise ValidationError("Statut de dossier inconnu.")
    if status == previous_status:
        application.status = previous_status
        return application
    allowed = COMMON_TRANSITIONS.get(previous_status, set()) | PROFILE_TRANSITIONS.get(
        current.profile_type, {}
    ).get(previous_status, set())
    if status not in allowed:
        raise ValidationError(f"Transition de « {previous_status} » vers « {status} » interdite.")

    current.status = status
    current.save(update_fields=["status"])
    _record_event(current, previous_status=previous_status, status=status, actor=actor, note=note)
    application.status = status
    return application
