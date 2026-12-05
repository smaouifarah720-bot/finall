from django.contrib import admin

from .models import ApplicationNotification


@admin.register(ApplicationNotification)
class ApplicationNotificationAdmin(admin.ModelAdmin):
    list_display = ("application", "recipient", "event_key", "channel", "delivery_status", "created_at", "sent_at")
    list_filter = ("channel", "delivery_status", "created_at")
    search_fields = ("application__reference", "event_key")
    readonly_fields = (
        "application", "recipient", "event", "event_key", "title", "message",
        "channel", "delivery_status", "created_at", "sent_at", "read_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
