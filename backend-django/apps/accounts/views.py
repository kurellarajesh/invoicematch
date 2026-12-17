from drf_spectacular.utils import extend_schema
from rest_framework import status
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.serializers import (
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    RoleUpdateSerializer,
    UserSerializer,
)
from apps.accounts.models import Role, User
from apps.accounts.repositories import UserRepository
from apps.accounts.services import AccountService, AuthService, PasswordResetService, UserAdminService
from apps.core.permissions import roles_required


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(request=RegisterSerializer, responses={201: UserSerializer}, tags=["auth"], summary="Register")
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AuthService.register(**serializer.validated_data)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(tags=["auth"], summary="Log in and obtain JWT access/refresh tokens")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class RefreshView(TokenRefreshView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(tags=["auth"], summary="Exchange a refresh token for a new access token")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutView(APIView):
    @extend_schema(request=LogoutSerializer, responses={204: None}, tags=["auth"], summary="Log out (blacklist refresh token)")
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            AuthService.logout(serializer.validated_data["refresh"])
        except TokenError as exc:
            raise ValidationError({"refresh": [str(exc)]})
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """The authenticated user's own profile."""

    @extend_schema(responses=UserSerializer, tags=["profile"], summary="Get my profile")
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(request=ProfileUpdateSerializer, responses=UserSerializer, tags=["profile"], summary="Update my profile")
    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AccountService.update_profile(request.user, **serializer.validated_data)
        return Response(UserSerializer(user).data)


class ChangePasswordView(APIView):
    @extend_schema(request=ChangePasswordSerializer, responses={204: None}, tags=["profile"], summary="Change my password")
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        AccountService.change_password(request.user, **serializer.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(request=ForgotPasswordSerializer, responses={200: None}, tags=["auth"], summary="Request a password reset email")
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        PasswordResetService.request_reset(serializer.validated_data["email"])
        # Same response whether or not the account exists (prevents user enumeration).
        return Response({"detail": "If an account exists for that email, a reset link has been sent."})


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(request=ResetPasswordSerializer, responses={200: None}, tags=["auth"], summary="Set a new password using a reset link")
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        PasswordResetService.confirm_reset(**serializer.validated_data)
        return Response({"detail": "Password has been reset. You can now log in."})


class UserListView(APIView):
    """Admin: list users, optionally filtered by ?search= and ?role=."""

    permission_classes = [roles_required(Role.ADMIN)]

    @extend_schema(responses=UserSerializer(many=True), tags=["admin"], summary="List users (admin)")
    def get(self, request):
        users = UserRepository.list_users(
            search=request.query_params.get("search", ""), role=request.query_params.get("role", "")
        )
        return Response(UserSerializer(users, many=True).data)


class UserRoleView(APIView):
    """Admin: change a user's role or activate/deactivate the account."""

    permission_classes = [roles_required(Role.ADMIN)]

    @extend_schema(request=RoleUpdateSerializer, responses=UserSerializer, tags=["admin"], summary="Change a user's role (admin)")
    def patch(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        serializer = RoleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = UserAdminService.change_role(actor=request.user, target=target, **serializer.validated_data)
        return Response(UserSerializer(user).data)
