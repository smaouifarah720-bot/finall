from django.contrib import admin

from .models import Partner, PartnerAssignment


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ("name", "domain", "contact_user", "is_active")
    list_filter = ("is_active", "domain")
    search_fields = ("name", "domain", "contact_user__email")


@admin.register(PartnerAssignment)
class PartnerAssignmentAdmin(admin.ModelAdmin):
    list_display = ("application", "partner", "assigned_user", "decision", "assigned_at")
    list_filter = ("decision", "partner")
    search_fields = ("application__reference", "partner__name", "assigned_user__email")
    list_select_related = ("application", "partner", "assigned_user")