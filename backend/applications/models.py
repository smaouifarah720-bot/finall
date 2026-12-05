import uuid

from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator
from django.db import models


class Application(models.Model):
    class ProfileType(models.TextChoices):
        OWNER = "owner", "Porteur de projet"
        OTHER = "other", "Autre profil"

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Dossier reçu"
        ANALYZED = "analyzed", "CV analysé"
        REVIEW = "review", "À vérifier"
        BANK_PENDING = "bank_pending", "En attente de la banque"
        OWNER_ASSESSMENT = "owner_assessment", "Évaluation owner"
        OWNER_CREDIT = "owner_credit", "Décision crédit"
        CREDIT_APPROVED = "credit_approved", "Crédit accordé"
        CREDIT_DECLINED = "credit_declined", "Crédit refusé"
        PARTNER_ASSIGNMENT = "partner_assignment", "Affectation partenaire"
        PARTNER_REVIEW = "partner_review", "Étude partenaire"
        PARTNER_ACCEPTED = "partner_accepted", "Partenaire intéressé"
        PARTNER_DECLINED = "partner_declined", "Refus partenaire"
        INTERVIEW_SCHEDULED = "interview_scheduled", "Entretien planifié"
        INTERVIEW_COMPLETE = "interview_complete", "Entretien terminé"
        ACCEPTED = "accepted", "Dossier accepté"
        ACCOUNT_OPENING = "account_opening", "Ouverture du compte"
        ACCOUNT_CREATED = "account_created", "Compte créé"
        REJECTED = "rejected", "Dossier refusé"

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="applications",
        null=True,
        blank=True,
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    cin = models.CharField(max_length=32)
    profile_type = models.CharField(max_length=12, choices=ProfileType.choices)
    cv = models.FileField(upload_to="applications/cv/", validators=[FileExtensionValidator(["pdf", "docx", "txt"])])
    photo = models.FileField(upload_to="applications/photos/", validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])])
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.SUBMITTED)
    resume_domain = models.CharField(max_length=80, default="À vérifier")
    classification_confidence = models.FloatField(default=0)
    decision_note = models.TextField(blank=True)
    consent_at = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.reference})"


class CVAnalysis(models.Model):
    application = models.OneToOneField(
        Application, on_delete=models.CASCADE, related_name="cv_analysis"
    )
    domain = models.CharField(max_length=80)
    skills = models.JSONField(default=list, blank=True)
    score = models.PositiveSmallIntegerField(validators=[MaxValueValidator(100)])
    extracted_text = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(score__lte=100), name="cv_score_lte_100")
        ]


