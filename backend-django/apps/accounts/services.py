"""Business logic for authentication. Views stay thin and call into this layer."""
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import Role, User
from apps.accounts.repositories import UserRepository
from apps.core.exceptions import ConflictError


class AuthService:
    @staticmethod
    def register(*, email: str, password: str, first_name: str, last_name: str = "", phone: str = "") -> User:
        """Self-registration always creates a VIEWER. Only an admin can elevate a role."""
        if UserRepository.email_exists(email):
            raise ConflictError("An account with this email already exists.")
        return UserRepository.create(
            email=email, password=password, first_name=first_name, last_name=last_name, phone=phone,
            role=Role.VIEWER,
        )

    @staticmethod
    def logout(refresh_token: str) -> None:
        """Invalidate the refresh token so it can no longer be used to mint access tokens."""
        RefreshToken(refresh_token).blacklist()
