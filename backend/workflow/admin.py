from django.contrib import admin

from .models import ApplicationEvent


@admin.register(ApplicationEvent)
class ApplicationEventAdmin(admin.ModelAdmin):
    list_display = ("application", "previous_status", "new_status", "actor", "created_at")
    list_filter = ("previous_status", "new_status", "created_at")
    search_fields = ("application__reference", "note", "actor__email")
    readonly_fields = ("application", "actor", "previous_status", "new_status", "note", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False