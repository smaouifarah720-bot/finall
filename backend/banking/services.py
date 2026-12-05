from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404

from accounts.roles import Role
from applications.models import Application
from partners.models import Partner, PartnerAssignment
from workflow.services import transition_application
from .models import AccountOpening


Status = Application.Status


@transaction.atomic
def open_simulated_account(application, *, actor=None):
    current = Application.objects.select_for_update().get(pk=application.pk)
    eligible_status = {
        Application.ProfileType.OWNER: Status.CREDIT_APPROVED,
        Application.ProfileType.OTHER: Status.ACCEPTED,
    }.get(current.profile_type)
    if current.status == Status.ACCOUNT_CREATED:
        return current.account_opening
    if eligible_status is None or current.status != eligible_status:
        raise ValidationError({"status": "Le dossier doit être accepté avant l’ouverture du compte."})

    account, _ = AccountOpening.objects.get_or_create(application=current)
    if account.status != AccountOpening.Status.CREATED or not account.account_reference:
        account.account_reference = f"NORIA-DEMO-{current.reference.hex.upper()}"
    account.status = AccountOpening.Status.CREATED
    if account.opened_at is None:
        account.opened_at = timezone.now()
    account.save(update_fields=["status", "account_reference", "opened_at"])
    transition_application(application, status=Status.ACCOUNT_CREATED, actor=actor)
    return account


def eligible_partners():
    return Partner.objects.filter(
        is_active=True,
        contact_user__is_active=True,
        contact_user__is_staff=False,
        contact_user__is_superuser=False,
        contact_user__groups__name=Role.PARTNER,
    ).exclude(contact_user__groups__name=Role.BANK_AGENT).order_by("pk")


def matching_partner(application):
    domain = application.resume_domain.strip().casefold()
    return next((
        partner for partner in eligible_partners()
        if domain in {item.strip().casefold() for item in (partner.domain, *partner.domains)}
    ), None)


def _assign(application, partner, actor):
    if application.profile_type != Application.ProfileType.OTHER or application.status not in {
        Status.BANK_PENDING, Status.PARTNER_ASSIGNMENT, Status.PARTNER_REVIEW,
    }:
        raise ValidationError({"status": "Le dossier emploi doit être validé avant toute affectation."})

    assignment, _ = PartnerAssignment.objects.get_or_create(application=application)
    if assignment.decision != PartnerAssignment.Decision.PENDING:
        raise ValidationError({"status": "La société a déjà rendu sa décision."})
    if assignment.partner_id != partner.pk or assignment.assigned_user_id != partner.contact_user_id:
        assignment.partner = partner
        assignment.assigned_user_id = partner.contact_user_id
        assignment.assigned_at = timezone.now()
        assignment.note = ""
        assignment.save(update_fields=["partner", "assigned_user", "assigned_at", "note"])
    if application.status == Status.BANK_PENDING:
        transition_application(application, status=Status.PARTNER_ASSIGNMENT, actor=actor)
    return application


@transaction.atomic
def assign_application(*, application_id, actor, partner_id=None):
    application = get_object_or_404(Application.objects.select_for_update(), pk=application_id)
    if partner_id is None:
        assignment = getattr(application, "partner_assignment", None)
        partner = (
            eligible_partners().filter(pk=assignment.partner_id).first()
            if assignment and assignment.partner_id else None
        ) or matching_partner(application)
    else:
        partner = eligible_partners().filter(pk=partner_id).first()
    if partner is None:
        raise ValidationError({"partner": "Aucune société éligible. Sélectionnez une société active."})
    return _assign(application, partner, actor)


@transaction.atomic
def validate_application(*, application_id, actor, domain=None):
    application = get_object_or_404(Application.objects.select_for_update(), pk=application_id)
    if application.profile_type == Application.ProfileType.OTHER and application.status in {
        Status.BANK_PENDING, Status.PARTNER_ASSIGNMENT, Status.PARTNER_REVIEW,
    } and (domain is None or domain == application.resume_domain):
        return application
    if application.status == Status.REVIEW:
        if domain is None:
            raise ValidationError({"domain": "Confirmez le domaine après vérification du CV."})
    elif application.status != Status.ANALYZED:
        raise ValidationError({"status": "Seul un dossier analysé ou à vérifier peut être validé."})

    if domain is not None and application.resume_domain != domain:
        application.resume_domain = domain
        application.save(update_fields=["resume_domain"])
    if application.status == Status.REVIEW:
        transition_application(application, status=Status.ANALYZED, actor=actor)
    if application.profile_type == Application.ProfileType.OTHER:
        transition_application(application, status=Status.BANK_PENDING, actor=actor)
        partner = matching_partner(application)
        if partner:
            _assign(application, partner, actor)
    return application
