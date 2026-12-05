from django.contrib import admin

from .models import Application
from workflow.services import record_submission


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "last_name",
        "first_name",
        "profile_type",
        "status",
        "resume_domain",
        "created_at",
    )
    list_filter = ("profile_type", "status", "resume_domain")
    search_fields = ("first_name", "last_name", "cin", "reference", "user__email")
    list_select_related = ("user",)
    readonly_fields = ("reference", "created_at", "consent_at", "classification_confidence", "status")
    fieldsets = (
        ("Identité et pièces", {"fields": ("reference", "user", "first_name", "last_name", "cin", "profile_type", "cv", "photo", "consent_at", "created_at")}),
        ("Qualification", {"fields": ("status", "resume_domain", "classification_confidence")}),
        ("Décision", {"fields": ("decision_note",)}),
    )

    def save_model(self, request, obj, form, change):
        if change:
            obj.status = Application.objects.select_for_update().get(pk=obj.pk).status
        super().save_model(request, obj, form, change)
        if not change:
            record_submission(obj, actor=request.user, note=obj.decision_note)


