"""Business logic for authentication. Views stay thin and call into this layer."""
import logging

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.services import record_event
from apps.accounts.models import Role, User
from apps.accounts.repositories import UserRepository
from apps.core.exceptions import ConflictError

logger = logging.getLogger(__name__)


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


class AccountService:
    @staticmethod
    def update_profile(user: User, **fields) -> User:
        return UserRepository.update_profile(user, **fields)

    @staticmethod
    def change_password(user: User, *, current_password: str, new_password: str) -> None:
        if not user.check_password(current_password):
            raise ValidationError({"current_password": ["Current password is incorrect."]})
        if current_password == new_password:
            raise ValidationError({"new_password": ["New password must be different from the current password."]})
        UserRepository.set_password(user, new_password)
        UserRepository.revoke_all_refresh_tokens(user)


class PasswordResetService:
    @staticmethod
    def request_reset(email: str) -> None:
        """Send a reset link if the account exists. Callers must respond identically either way,
        so the endpoint cannot be used to discover which emails are registered."""
        user = UserRepository.get_by_email(email)
        if not user or not user.is_active:
            logger.info("Password reset requested for unknown or inactive account")
            return
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
        send_mail(
            subject="Reset your InvoiceMatch password",
            message=(
                f"Hi {user.first_name},\n\nUse the link below to set a new password. "
                f"It expires in 1 hour.\n\n{link}\n\nIf you did not request this, ignore this email."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )
        logger.info("Password reset email sent to user id=%s", user.pk)

    @staticmethod
    def confirm_reset(*, uid: str, token: str, new_password: str) -> None:
        invalid = ValidationError({"token": ["This reset link is invalid or has expired."]})
        try:
            user = UserRepository.get_by_id(int(force_str(urlsafe_base64_decode(uid))))
        except (ValueError, TypeError, OverflowError):
            raise invalid
        if not user or not user.is_active or not default_token_generator.check_token(user, token):
            raise invalid
        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": list(exc.messages)})
        UserRepository.set_password(user, new_password)  # changing the hash also invalidates this token
        UserRepository.revoke_all_refresh_tokens(user)


class UserAdminService:
    @staticmethod
    def change_role(*, actor: User, target: User, role: str, is_active=None) -> User:
        """Admin-only. Guards against locking the platform out of its last administrator."""
        losing_admin = target.role == Role.ADMIN and (role != Role.ADMIN or is_active is False)
        if losing_admin and UserRepository.count_active_admins() <= 1:
            raise ConflictError("Cannot demote or deactivate the last active administrator.")
        if target.pk == actor.pk and role != Role.ADMIN:
            raise ConflictError("Administrators cannot remove their own admin role.")
        fields = {"role": role}
        if is_active is not None:
            fields["is_active"] = is_active
        logger.info("User id=%s role changed %s -> %s by admin id=%s", target.pk, target.role, role, actor.pk)
        record_event(actor, "user.role_changed", "user", target.pk, f"{target.email}: {target.role} -> {role}",
                     {"from": target.role, "to": role, "is_active": is_active})
        return UserRepository.update_profile(target, **fields)
