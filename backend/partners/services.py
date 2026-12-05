from django.db import transaction
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404

from applications.models import Application
from workflow.services import transition_application

from .models import PartnerAssignment


def assigned_to(user):
    return PartnerAssignment.objects.filter(
        assigned_user=user, partner__contact_user=user, partner__is_active=True,
    )


def lock_assigned_application(application_id, actor):
    get_object_or_404(assigned_to(actor), application_id=application_id)
    application = get_object_or_404(Application.objects.select_for_update(), pk=application_id)
    assignment = get_object_or_404(assigned_to(actor), application_id=application_id)
    return application, assignment


@transaction.atomic
def record_partner_decision(*, application_id, actor, decision=None, note=None):
    application, assignment = lock_assigned_application(application_id, actor)
    if application.profile_type != Application.ProfileType.OTHER:
        raise ValidationError({"application": "Cette action concerne les dossiers emploi."})
    decision = decision or assignment.decision
    pending = PartnerAssignment.Decision.PENDING
    if assignment.decision != pending and decision != assignment.decision:
        raise ValidationError({"decision": "La décision de la société a déjà été rendue."})

    if assignment.decision == pending:
        if application.status == Application.Status.PARTNER_ASSIGNMENT:
            transition_application(application, status=Application.Status.PARTNER_REVIEW, actor=actor)
        if application.status != Application.Status.PARTNER_REVIEW:
            raise ValidationError({"decision": "Le dossier doit être en étude par votre société."})
        if decision != pending:
            target = {
                PartnerAssignment.Decision.ACCEPTED: Application.Status.PARTNER_ACCEPTED,
                PartnerAssignment.Decision.DECLINED: Application.Status.PARTNER_DECLINED,
            }[decision]
            transition_application(application, status=target, actor=actor, note=note or "")

    assignment.decision = decision
    if note is not None:
        assignment.note = note
    assignment.save(update_fields=["decision", "note"])
    assignment.application = application
    return assignment
