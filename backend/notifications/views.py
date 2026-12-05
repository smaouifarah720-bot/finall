from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics
from rest_framework.response import Response

from accounts.roles import IsCandidate
from applications.views import ApplicationPagination

from .models import ApplicationNotification
from .serializers import NotificationFilterSerializer, NotificationSerializer


def inbox(user):
    return ApplicationNotification.objects.filter(
        recipient=user, channel=ApplicationNotification.Channel.IN_APP,
    )


class InboxPagination(ApplicationPagination):
    def get_paginated_response_schema(self, schema):
        result = super().get_paginated_response_schema(schema)
        result["properties"]["unread_count"] = {"type": "integer", "minimum": 0}
        result["required"].append("unread_count")
        return result


@extend_schema_view(get=extend_schema(parameters=[NotificationFilterSerializer]))
class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsCandidate]
    pagination_class = InboxPagination

    def get_queryset(self):
        filters = NotificationFilterSerializer(data=self.request.query_params.dict())
        filters.is_valid(raise_exception=True)
        notifications = inbox(self.request.user).order_by("-created_at", "-pk")
        if filters.validated_data.get("unread"):
            notifications = notifications.filter(read_at__isnull=True)
        return notifications

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["unread_count"] = inbox(request.user).filter(read_at__isnull=True).count()
        return response


class NotificationReadView(generics.GenericAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsCandidate]

    def get_queryset(self):
        return inbox(self.request.user)

    @extend_schema(request=None, responses=NotificationSerializer)
    def patch(self, request, pk):
        self.get_queryset().filter(pk=pk, read_at__isnull=True).update(read_at=timezone.now())
        return Response(self.get_serializer(self.get_object()).data)
