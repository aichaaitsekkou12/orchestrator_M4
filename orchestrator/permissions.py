"""Internal authentication permissions."""

import secrets

from django.conf import settings
from rest_framework.exceptions import APIException
from rest_framework.permissions import BasePermission


class InternalAuthenticationError(APIException):
    status_code = 401
    default_detail = "Internal authentication required."
    default_code = "UNAUTHORIZED"


class InternalTokenPermission(BasePermission):
    """Require the configured M3 internal token."""

    def has_permission(self, request, view):
        expected_token = getattr(settings, "INTERNAL_TOKEN", "")
        supplied_token = request.headers.get("X-Internal-Token", "")

        if not expected_token or not supplied_token:
            raise InternalAuthenticationError()

        if not secrets.compare_digest(
            str(supplied_token),
            str(expected_token),
        ):
            raise InternalAuthenticationError()

        return True
