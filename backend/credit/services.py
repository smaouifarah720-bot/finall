from django.db import transaction
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404

from applications.models import Application
from banking.services import open_simulated_account
from workflow.services import transition_application

from .models import OwnerAssessment, StartupProject


@transaction.atomic
def submit_project(*, candidate, application_id, values):
    application = get_object_or_404(
        Application.objects.select_for_update(), pk=application_id, user=candidate
    )
    if application.profile_type != Application.ProfileType.OWNER:
        raise ValidationError({"application": "Le dépôt de projet est réservé aux porteurs de projet."})
    if hasattr(application, "startup_project"):
        raise ValidationError({"application": "Ce dossier possède déjà un projet startup."})
    if application.status != Application.Status.ANALYZED:
        raise ValidationError({"application": "Le CV doit être analysé et validé avant le dépôt du projet."})

    project = StartupProject.objects.create(application=application, **values)
    description_words = len(project.description.split())
    # This demonstration score measures dossier completeness only.
    score = 40 + min(description_words, 60)
    OwnerAssessment.objects.update_or_create(application=application, defaults={"score": score})
    transition_application(application, status=Application.Status.OWNER_ASSESSMENT, actor=candidate)
    return project


@transaction.atomic
def decide_credit(*, application_id, actor, decision, note):
    application = get_object_or_404(Application.objects.select_for_update(), pk=application_id)
    if application.profile_type != Application.ProfileType.OWNER or not hasattr(application, "startup_project"):
        raise ValidationError({"application": "Un projet startup évalué est requis pour décider du crédit."})
    assessment = application.owner_assessment
    if assessment.decision != OwnerAssessment.Decision.PENDING:
        if assessment.decision == decision:
            if application.status == Application.Status.CREDIT_APPROVED and decision == OwnerAssessment.Decision.APPROVED:
                open_simulated_account(application, actor=actor)
            return application
        raise ValidationError({"decision": "La décision de crédit a déjà été rendue."})

    target = {
        OwnerAssessment.Decision.APPROVED: Application.Status.CREDIT_APPROVED,
        OwnerAssessment.Decision.DECLINED: Application.Status.CREDIT_DECLINED,
    }[decision]
    if application.status not in {Application.Status.OWNER_ASSESSMENT, Application.Status.OWNER_CREDIT}:
        raise ValidationError({"status": "Le dossier doit être en évaluation de crédit."})
    transition_application(application, status=target, actor=actor, note=note)
    assessment.decision = decision
    assessment.note = note
    assessment.save(update_fields=["decision", "note"])
    if decision == OwnerAssessment.Decision.APPROVED:
        open_simulated_account(application, actor=actor)
    return application
