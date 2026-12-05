from rest_framework import generics, status
from rest_framework.response import Response

from accounts.roles import IsCandidate

from .serializers import StartupProjectSerializer
from .services import submit_project


class StartupProjectView(generics.CreateAPIView):
    permission_classes = [IsCandidate]
    serializer_class = StartupProjectSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data.copy()
        project = submit_project(
            candidate=request.user, application_id=values.pop("application_id"), values=values,
        )
        return Response(self.get_serializer(project).data, status=status.HTTP_201_CREATED)
