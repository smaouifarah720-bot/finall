from enum import StrEnum

from rest_framework.permissions import BasePermission


class Role(StrEnum):
    CANDIDATE = "user"
    BANK_AGENT = "bank_agent"
    PARTNER = "partner"
    ADMIN = "admin"


def user_role(user):
    if user.is_staff or user.is_superuser:
        return Role.ADMIN
    groups = set(user.groups.values_list("name", flat=True))
    for role in (Role.BANK_AGENT, Role.PARTNER):
        if role in groups:
            return role
    return Role.CANDIDATE


class IsCandidate(BasePermission):
    message = "Un compte candidat est requis."

    def has_permission(self, request, view):
        return request.user.is_authenticated and user_role(request.user) == Role.CANDIDATE


class IsAdministrator(BasePermission):
    message = "Un compte administrateur est requis."

    def has_permission(self, request, view):
        return request.user.is_authenticated and user_role(request.user) == Role.ADMIN


class IsBankOperator(BasePermission):
    message = "Un compte agent bancaire ou administrateur est requis."

    def has_permission(self, request, view):
        return request.user.is_authenticated and user_role(request.user) in {Role.BANK_AGENT, Role.ADMIN}
