"""Data-access layer: the only place in the accounts app that talks to the ORM for users."""
from typing import Optional

from django.db import models

from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.accounts.models import Role, User


class UserRepository:
    @staticmethod
    def email_exists(email: str) -> bool:
        return User.objects.filter(email__iexact=email).exists()

    @staticmethod
    def get_by_email(email: str) -> Optional[User]:
        return User.objects.filter(email__iexact=email).first()

    @staticmethod
    def get_by_id(user_id: int) -> Optional[User]:
        return User.objects.filter(pk=user_id).first()

    @staticmethod
    def create(*, email: str, password: str, first_name: str, last_name: str = "", phone: str = "",
               role: str = Role.VIEWER) -> User:
        return User.objects.create_user(
            email=email, password=password, first_name=first_name, last_name=last_name, phone=phone, role=role
        )

    @staticmethod
    def update_profile(user: User, **fields) -> User:
        for name, value in fields.items():
            setattr(user, name, value)
        user.save(update_fields=[*fields.keys(), "updated_at"])
        return user

    @staticmethod
    def set_password(user: User, raw_password: str) -> None:
        user.set_password(raw_password)
        user.save(update_fields=["password", "updated_at"])

    @staticmethod
    def revoke_all_refresh_tokens(user: User) -> None:
        """Blacklist every outstanding refresh token, which ends all of the user's sessions."""
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)

    @staticmethod
    def list_users(*, search: str = "", role: str = ""):
        qs = User.objects.all()
        if search:
            qs = qs.filter(
                models.Q(email__icontains=search) | models.Q(first_name__icontains=search) | models.Q(last_name__icontains=search)
            )
        if role:
            qs = qs.filter(role=role)
        return qs

    @staticmethod
    def count_active_admins() -> int:
        return User.objects.filter(role=Role.ADMIN, is_active=True).count()
