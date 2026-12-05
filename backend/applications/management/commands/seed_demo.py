from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test.utils import override_settings
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from accounts.roles import Role, user_role
from applications.models import Application
from applications.services.analysis import analyze_application
from banking.services import assign_application
from credit.models import OwnerAssessment
from credit.services import decide_credit, submit_project
from interviews.models import Interview
from interviews.services import record_interview_outcome, schedule_interview
from partners.models import Partner, PartnerAssignment
from partners.services import record_partner_decision
from workflow.services import record_submission, transition_application


DEMO_DOMAIN = "noria.test"
Profile = Application.ProfileType

COMPANIES = [
    ("atlas", "Atlas Finance Démo", "Finance", ["Finance", "Commerce"]),
    ("tilia", "Tilia Tech Démo", "Informatique", ["Informatique", "Ingénierie"]),
    ("tandem", "Tandem Services Démo", "Santé", ["Santé", "Commerce", "Autre"]),
]


@dataclass(frozen=True)
class Candidate:
    first_name: str
    last_name: str
    profile: str
    summary: str
    age_days: int
    disposition: str = ""
    project_name: str = ""
    project_sector: str = ""
    project_description: str = ""
    amount: str = ""


CANDIDATES = [
    Candidate("Amal", "Exemple", Profile.OTHER, "Finance audit comptabilite budget", 1),
    Candidate("Yanis", "Exemple", Profile.OTHER, "Informatique logiciel python reseau", 2, "assigned"),
    Candidate("Nour", "Exemple", Profile.OTHER, "Sante infirmier medical clinique", 3, "interview"),
    Candidate("Sami", "Exemple", Profile.OTHER, "Vente marketing commercial client", 5, "declined"),
    Candidate("Lina", "Exemple", Profile.OTHER, "Parcours general et travail en equipe", 6),
    Candidate("Adel", "Exemple", Profile.OTHER, "Ingenierie mecanique electrique industriel", 9, "hired"),
    Candidate(
        "Maya", "Exemple", Profile.OWNER, "Finance audit banque budget", 2,
        project_name="Solstice Budget", project_sector="Finance",
        project_description="Application fictive qui aide les petits commerces à suivre leurs entrées et sorties. "
        "Le projet prévoit un atelier de prise en main et un tableau de suivi des dépenses.",
        amount="25000.00",
    ),
    Candidate(
        "Inès", "Exemple", Profile.OWNER, "Informatique logiciel python developpement", 4, "approved",
        "Comptoir Numérique", "Informatique",
        "Service fictif de gestion de commandes pour artisans. L’équipe souhaite financer une démonstration, "
        "mesurer les délais de traitement et recueillir les retours d’un premier groupe de commerces pilotes.",
        "42000.00",
    ),
    Candidate(
        "Rayan", "Exemple", Profile.OWNER, "Vente marketing commercial negociation", 7, "declined",
        "Vitrine Locale", "Commerce", "Atelier fictif de vente et de distribution de produits artisanaux.",
        "18000.00",
    ),
    Candidate("Aya", "Exemple", Profile.OWNER, "Ingenierie mecanique electrique industriel", 0),
]


def demo_user(slug, password, first_name="", last_name="", *, staff=False, group=None):
    user_model = get_user_model()
    email = f"{slug}@{DEMO_DOMAIN}"
    if user_model.objects.filter(email__iexact=email).exclude(username=email).exists():
        raise CommandError(f"Adresse de démonstration déjà utilisée par un autre identifiant : {email}.")
    user, created = user_model.objects.get_or_create(
        username=email,
        defaults={
            "email": email, "first_name": first_name, "last_name": last_name,
            "is_staff": staff, "is_superuser": staff,
        },
    )
    if user.email != email:
        raise CommandError(f"L’identifiant de démonstration {email} est déjà associé à une autre adresse.")
    if created:
        user.set_password(password)
        user.save(update_fields=["password"])
        if group:
            user.groups.add(Group.objects.get_or_create(name=group)[0])
    expected_role = Role.ADMIN if staff else Role(group) if group else Role.CANDIDATE
    if not user.is_active or user_role(user) != expected_role or (staff and not user.is_superuser):
        raise CommandError(f"Le compte {email} existe déjà avec un rôle ou un accès différent.")
    return user


def make_cv(candidate):
    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
    })
    stream = DecodedStreamObject()
    stream.set_data(
        f"BT /F1 18 Tf 54 760 Td (baweba - CV fictif de demonstration) Tj "
        f"0 -42 Td /F1 12 Tf ({candidate.summary}) Tj ET".encode("ascii")
    )
    page[NameObject("/Contents")] = stream
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def make_photo(candidate):
    photo = Image.new("RGB", (160, 160), "#d7eee9")
    draw = ImageDraw.Draw(photo)
    initials = candidate.first_name[0] + candidate.last_name[0]
    draw.text((80, 80), initials, fill="#154e56", font=ImageFont.load_default(size=46), anchor="mm")
    output = BytesIO()
    photo.save(output, format="PNG")
    return output.getvalue()


def add_candidate(index, scenario, agent, password, stored, companies_by_domain):
    user = demo_user(f"candidat{index:02d}", password, scenario.first_name, scenario.last_name)
    if user.applications.exists():
        return False

    application = Application(
        user=user, first_name=scenario.first_name, last_name=scenario.last_name,
        cin=f"FICTIF{index:03d}", profile_type=scenario.profile,
    )
    for field, filename, content in (
        (application.cv, f"noria-demo-{index:02d}.pdf", make_cv(scenario)),
        (application.photo, f"noria-demo-{index:02d}.png", make_photo(scenario)),
    ):
        field.save(filename, ContentFile(content), save=False)
        stored.append((field.storage, field.name))
    application.save()
    record_submission(application, actor=user)
    if scenario.age_days:
        submitted_at = application.created_at - timedelta(days=scenario.age_days)
        Application.objects.filter(pk=application.pk).update(created_at=submitted_at, consent_at=submitted_at)
        application.events.filter(previous_status="").update(created_at=submitted_at)
        application.notifications.filter(event_key=Application.Status.SUBMITTED).update(created_at=submitted_at)
    analyze_application(application.pk)

    if scenario.profile == Profile.OWNER and scenario.project_name:
        seed_project(application, scenario, agent, user)
    elif scenario.profile == Profile.OTHER and scenario.disposition:
        application.refresh_from_db()
        company = companies_by_domain[application.resume_domain]
        seed_employment(application, scenario.disposition, agent, company)
    return True


def seed_project(application, scenario, agent, candidate):
    submit_project(candidate=candidate, application_id=application.pk, values={
        "name": scenario.project_name, "sector": scenario.project_sector,
        "description": scenario.project_description, "requested_amount": Decimal(scenario.amount),
    })
    if scenario.disposition:
        decide_credit(
            application_id=application.pk, actor=agent,
            decision=OwnerAssessment.Decision(scenario.disposition), note="Décision fictive de démonstration.",
        )


def seed_employment(application, disposition, agent, company):
    transition_application(application, status=Application.Status.BANK_PENDING, actor=agent)
    assign_application(application_id=application.pk, actor=agent, partner_id=company.pk)
    if disposition == "assigned":
        return
    assignment = application.partner_assignment
    contact = assignment.assigned_user
    decision = PartnerAssignment.Decision.DECLINED if disposition == "declined" else PartnerAssignment.Decision.ACCEPTED
    record_partner_decision(application_id=application.pk, actor=contact, decision=decision)
    if disposition == "declined":
        return
    interview, _ = schedule_interview(
        application_id=application.pk, actor=contact, scheduled_at=timezone.now() + timedelta(days=1),
        location="Salle de démonstration · entretien fictif",
    )
    Interview.objects.filter(pk=interview.pk).update(scheduled_at=timezone.now() - timedelta(hours=1))
    if disposition == "hired":
        record_interview_outcome(interview=interview, actor=contact, outcome=Interview.Status.FAVORABLE, note="")


class Command(BaseCommand):
    help = "Crée les comptes et les dix dossiers fictifs baweba avec NORIA_DEMO_PASSWORD."

    def handle(self, *args, **options):
        password = os.environ.get("NORIA_DEMO_PASSWORD")
        if not password:
            raise CommandError("Définissez NORIA_DEMO_PASSWORD pour les comptes de démonstration.")
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error

        stored = []
        try:
            with override_settings(NOTIFICATION_EMAIL_ENABLED=False), transaction.atomic():
                agent = demo_user("banque", password, "Agent", "Démo", group="bank_agent")
                demo_user("admin", password, "Admin", "Démo", staff=True)
                companies_by_domain = {}
                for slug, name, domain, domains in COMPANIES:
                    contact = demo_user(slug, password, "Contact", "Démo", group="partner")
                    company, _ = Partner.objects.get_or_create(name=name, defaults={
                        "domain": domain, "domains": domains, "contact_user": contact,
                    })
                    if company.contact_user_id != contact.pk:
                        raise CommandError(f"La société {name} est déjà liée à un autre compte.")
                    for company_domain in domains:
                        companies_by_domain.setdefault(company_domain, company)
                created = sum(
                    add_candidate(index, scenario, agent, password, stored, companies_by_domain)
                    for index, scenario in enumerate(CANDIDATES, start=1)
                )
        except Exception:
            for storage, name in stored:
                storage.delete(name)
            raise
        self.stdout.write(self.style.SUCCESS(f"Démonstration prête. {created} nouveau(x) dossier(s) sur 10."))
        self.stdout.write(
            f"Connexion : banque@{DEMO_DOMAIN}, admin@{DEMO_DOMAIN}, atlas@{DEMO_DOMAIN}, "
            f"tilia@{DEMO_DOMAIN}, tandem@{DEMO_DOMAIN}, candidat01@{DEMO_DOMAIN} à candidat10@{DEMO_DOMAIN}."
        )
