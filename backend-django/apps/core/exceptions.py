"""Centralized API error handling.

Every error response has the same shape so the frontend can handle it in one place:

    {"error": {"code": "validation_error", "message": "...", "details": {...}}}
"""
import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)

_CODE_BY_STATUS = {
    status.HTTP_400_BAD_REQUEST: "validation_error",
    status.HTTP_401_UNAUTHORIZED: "not_authenticated",
    status.HTTP_403_FORBIDDEN: "permission_denied",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
    status.HTTP_409_CONFLICT: "conflict",
    status.HTTP_429_TOO_MANY_REQUESTS: "throttled",
    status.HTTP_503_SERVICE_UNAVAILABLE: "service_unavailable",
}


class ConflictError(exceptions.APIException):
    """Raised by services when an action conflicts with current state (HTTP 409)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "The request conflicts with the current state of the resource."
    default_code = "conflict"


def _build(code, message, details=None):
    return {"error": {"code": code, "message": message, "details": details or {}}}


def custom_exception_handler(exc, context):
    # Translate Django exceptions into DRF ones so they get the standard treatment.
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(detail=exc.message_dict if hasattr(exc, "error_dict") else exc.messages)
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)

    if response is None:
        # Unhandled server error: log the traceback, but never leak internals to the client.
        view = context.get("view")
        logger.exception("Unhandled exception in %s", view.__class__.__name__ if view else "unknown view")
        return Response(
            _build("server_error", "An unexpected error occurred."),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code = _CODE_BY_STATUS.get(response.status_code, "error")
    data = response.data

    if isinstance(exc, exceptions.ValidationError):
        message, details = "Validation failed.", data
    elif isinstance(exc, exceptions.AuthenticationFailed):
        code, message, details = "authentication_failed", str(exc.detail), {}
    elif isinstance(data, dict) and "detail" in data:
        message, details = str(data["detail"]), {}
    else:
        message, details = "Request failed.", data

    if response.status_code >= 500:
        logger.error("Server error %s: %s", response.status_code, message)

    response.data = _build(code, message, details)
    return response
