from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions

from apps.core.exceptions import ConflictError, custom_exception_handler


def handle(exc):
    return custom_exception_handler(exc, {"view": None})


def test_validation_error_has_details():
    resp = handle(exceptions.ValidationError({"email": ["Enter a valid email."]}))
    assert resp.status_code == 400
    assert resp.data["error"]["code"] == "validation_error"
    assert resp.data["error"]["details"] == {"email": ["Enter a valid email."]}


def test_not_authenticated_is_401():
    resp = handle(exceptions.NotAuthenticated())
    assert resp.status_code == 401
    assert resp.data["error"]["code"] == "not_authenticated"


def test_permission_denied_is_403():
    resp = handle(exceptions.PermissionDenied())
    assert resp.status_code == 403
    assert resp.data["error"]["code"] == "permission_denied"


def test_django_http404_is_translated():
    resp = handle(Http404())
    assert resp.status_code == 404
    assert resp.data["error"]["code"] == "not_found"


def test_django_validation_error_is_translated():
    resp = handle(DjangoValidationError("Bad value"))
    assert resp.status_code == 400


def test_conflict_error_is_409():
    resp = handle(ConflictError("Already approved."))
    assert resp.status_code == 409
    assert resp.data["error"]["code"] == "conflict"


def test_unhandled_exception_returns_generic_500():
    resp = handle(RuntimeError("secret internals"))
    assert resp.status_code == 500
    assert "secret internals" not in str(resp.data)


def test_service_unavailable_has_its_own_code():
    resp = handle(exceptions.APIException("down"))  # default 500 first, then a 503 subclass
    assert resp.status_code == 500

    class Unavailable(exceptions.APIException):
        status_code = 503

    resp = handle(Unavailable("The assistant is not available right now."))
    assert resp.status_code == 503 and resp.data["error"]["code"] == "service_unavailable"
