"""Data-access layer: the only place in the accounts app that talks to the ORM for users."""
from typing import Optional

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
