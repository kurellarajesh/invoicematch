from types import SimpleNamespace

from apps.accounts.models import Role
from apps.core.permissions import read_any_write_roles, roles_required


def req(role=None, method="GET", authenticated=True):
    user = SimpleNamespace(is_authenticated=authenticated, role=role)
    return SimpleNamespace(user=user, method=method)


def test_roles_required_allows_listed_roles_only():
    perm = roles_required(Role.ADMIN, Role.APPROVER)()
    assert perm.has_permission(req(Role.ADMIN), None)
    assert perm.has_permission(req(Role.APPROVER), None)
    assert not perm.has_permission(req(Role.VIEWER), None)
    assert not perm.has_permission(req(None, authenticated=False), None)


def test_read_any_write_roles():
    perm = read_any_write_roles(Role.ADMIN, Role.AP_CLERK)()
    assert perm.has_permission(req(Role.VIEWER, "GET"), None)
    assert not perm.has_permission(req(Role.VIEWER, "POST"), None)
    assert perm.has_permission(req(Role.AP_CLERK, "POST"), None)
    assert not perm.has_permission(req(None, "GET", authenticated=False), None)
