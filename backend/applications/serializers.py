from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Application, CVAnalysis
from .services.analysis import enqueue_cv_analysis
from .services.classification import validate_resume_content
from accounts.services import create_candidate_account, validate_candidate_password
from accounts.serializers import candidate_email
from banking.models import AccountOpening
from credit.models import OwnerAssessment
from credit.serializers import StartupProjectSerializer
from interviews.models import Interview
from interviews.serializers import InterviewSerializer
from partners.models import PartnerAssignment
from workflow.models import ApplicationEvent
from workflow.services import record_submission


class ApplicationCreateSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(write_only=True, required=False, max_length=150)
    password = serializers.CharField(
        write_only=True, required=False, trim_whitespace=False, style={"input_type": "password"}
    )
    first_name = serializers.CharField(write_only=True, max_length=100)
    last_name = serializers.CharField(write_only=True, max_length=100)
    cin = serializers.CharField(write_only=True)
    consent = serializers.BooleanField(write_only=True)
    cv = serializers.FileField(write_only=True)
    photo = serializers.ImageField(write_only=True)

    class Meta:
        model = Application
        fields = ["id", "reference", "email", "password", "first_name", "last_name", "cin", "consent", "profile_type", "cv", "photo", "status", "resume_domain", "classification_confidence", "created_at"]
        read_only_fields = ["id", "reference", "status", "resume_domain", "classification_confidence", "created_at"]

    def validate(self, attrs):
        user = self.context["request"].user
        if user.is_authenticated:
            attrs.pop("email", None)
            attrs.pop("password", None)
            return attrs
        missing = {field: ["Ce champ est obligatoire."] for field in ("email", "password") if field not in attrs}
        if missing:
            raise serializers.ValidationError(missing)
        try:
            validate_candidate_password(
                attrs["password"],
                email=attrs["email"],
                first_name=attrs["first_name"],
                last_name=attrs["last_name"],
            )
        except ValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        try:
            attrs["email"] = candidate_email(attrs["email"])
        except serializers.ValidationError as error:
            raise serializers.ValidationError({"email": error.detail}) from error
        return attrs

    def validate_first_name(self, value):
        return value.strip()

    def validate_last_name(self, value):
        return value.strip()

    def validate_cin(self, value):
        normalized = value.strip().upper()
        if not normalized or len(normalized) > 32:
            raise serializers.ValidationError("Vérifiez le numéro de CIN.")
        return normalized

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError("Le consentement est requis pour envoyer le dossier.")
        return value

    def validate_cv(self, value):
        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError("Le CV ne doit pas dépasser 10 Mo.")
        suffix = Path(value.name).suffix.lower()
        if suffix not in {".pdf", ".docx", ".txt"}:
            raise serializers.ValidationError("Formats acceptés : PDF, DOCX ou TXT.")
        try:
            validate_resume_content(value, suffix)
        except ValueError as error:
            raise serializers.ValidationError(str(error)) from error
        return value

    def validate_photo(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("La photo ne doit pas dépasser 5 Mo.")
        valid_formats = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
        if valid_formats.get(Path(value.name).suffix.lower()) != value.image.format:
            raise serializers.ValidationError("La photo doit correspondre au format JPG, PNG ou WEBP annoncé.")
        return value

    def create(self, validated_data):
        validated_data.pop("consent")
        email = validated_data.pop("email", None)
        password = validated_data.pop("password", None)
        user = self.context["request"].user
        with transaction.atomic():
            if user.is_authenticated:
                user = get_user_model().objects.select_for_update().get(pk=user.pk)
                if user.applications.exists():
                    raise serializers.ValidationError("Votre compte possède déjà un dossier.")
            else:
                try:
                    user = create_candidate_account(
                        email=email,
                        password=password,
                        first_name=validated_data["first_name"],
                        last_name=validated_data["last_name"],
                    )
                except IntegrityError as error:
                    raise serializers.ValidationError(
                        {"email": ["Cette adresse e-mail est déjà utilisée."]}
                    ) from error
            application = super().create({**validated_data, "user": user})
            OwnerAssessment.objects.create(application=application)
            PartnerAssignment.objects.create(application=application)
            Interview.objects.create(application=application)
            AccountOpening.objects.create(application=application)
            record_submission(application, actor=user)
            transaction.on_commit(lambda: enqueue_cv_analysis(application.pk))
        return application


class CandidateCVAnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model = CVAnalysis
        fields = ["domain", "skills", "score"]
        read_only_fields = fields


class SubmissionReceiptSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    reference = serializers.UUIDField()
    profile_type = serializers.ChoiceField(choices=Application.ProfileType.choices)
    status = serializers.ChoiceField(choices=Application.Status.choices)
    resume_domain = serializers.CharField()
    classification_confidence = serializers.FloatField()
    created_at = serializers.DateTimeField()
    access = serializers.CharField(required=False)
    refresh = serializers.CharField(required=False)
    role = serializers.ChoiceField(choices=["user"], required=False)


class CandidateAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountOpening
        fields = ["account_reference", "opened_at"]
        read_only_fields = fields


class MyApplicationSerializer(serializers.ModelSerializer):
    cv_analysis = CandidateCVAnalysisSerializer(read_only=True)
    startup_project = StartupProjectSerializer(read_only=True)
    interview = InterviewSerializer(read_only=True)
    account = serializers.SerializerMethodField()

    class Meta:
        model = Application
        fields = [
            "id", "reference", "profile_type", "status", "resume_domain", "created_at",
            "cv_analysis", "startup_project", "interview", "account",
        ]
        read_only_fields = fields

    @extend_schema_field(CandidateAccountSerializer(allow_null=True))
    def get_account(self, application):
        account = getattr(application, "account_opening", None)
        if application.status == Application.Status.ACCOUNT_CREATED and account and account.account_reference:
            return CandidateAccountSerializer(account).data
        return None


class CandidateEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationEvent
        fields = ["previous_status", "new_status", "created_at"]
        read_only_fields = fields
