from rest_framework.permissions import BasePermission

from accounts.roles import Role, user_role


class IsPartnerUser(BasePermission):
    message = "Un compte partenaire est requis."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and user_role(request.user) == Role.PARTNER
        )
