from django.contrib import admin

from .models import Interview


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ("application", "scheduled_at", "status", "location")
    list_filter = ("status", "scheduled_at")
    search_fields = ("application__reference", "location")
    list_select_related = ("application",)