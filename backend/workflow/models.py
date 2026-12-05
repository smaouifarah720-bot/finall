from django.conf import settings
from django.db import models


class ApplicationEvent(models.Model):
    application = models.ForeignKey(
        "applications.Application", on_delete=models.CASCADE, related_name="events"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    previous_status = models.CharField(max_length=32, blank=True)
    new_status = models.CharField(max_length=32)
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "applications_applicationevent"
        ordering = ["-created_at"]