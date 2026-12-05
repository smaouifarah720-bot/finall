from django.contrib import admin

from .models import OwnerAssessment


@admin.register(OwnerAssessment)
class OwnerAssessmentAdmin(admin.ModelAdmin):
    list_display = ("application", "score", "rank", "decision")
    list_filter = ("decision",)
    search_fields = ("application__reference", "application__last_name")
    list_select_related = ("application",)