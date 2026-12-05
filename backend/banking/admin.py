from django.contrib import admin

from .models import AccountOpening


@admin.register(AccountOpening)
class AccountOpeningAdmin(admin.ModelAdmin):
    list_display = ("application", "status", "account_reference", "opened_at")
    list_filter = ("status",)
    search_fields = ("application__reference", "account_reference")
    list_select_related = ("application",)