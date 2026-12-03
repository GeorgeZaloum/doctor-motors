"""Sign-up, sign-in and the signed-in person's own account. Unauthenticated endpoints are throttled per
client and per account; their answers never reveal whether an email has an account."""
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.context import get_context
from shared.responses import no_content, ok
from shared.throttling import AccountRateThrottle, AuthRateThrottle, client_address

from ..services import mfa, passwords, registration, sessions, users
from . import serializers as s


def _email_key(prefix: str):
    def key(request) -> str:
        email = request.data.get("email") if hasattr(request.data, "get") else ""
        return f"{prefix}:{str(email or '').strip().lower()[:254]}"
    return staticmethod(key)


def _client(request) -> dict:
    return {"ip": client_address(request), "agent": request.META.get("HTTP_USER_AGENT", "")}


def _session(session) -> Response:
    return ok(s.SessionSerializer(session).data)


class PublicAuthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle, AccountRateThrottle]


class SignUpView(PublicAuthView):
    throttle_account = _email_key("signup")
    account_throttle_rate_setting = "SIGNUP_THROTTLE_RATE"

    @extend_schema(request=s.SignUpSerializer, responses={202: None})
    def post(self, request):
        data = s.SignUpSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        registration.sign_up(**data.validated_data)
        return Response(status=202)


class VerifyEmailView(PublicAuthView):
    throttle_classes = [AuthRateThrottle]

    @extend_schema(request=s.TokenSerializer, responses=s.UserSerializer)
    def post(self, request):
        data = s.TokenSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return ok(s.UserSerializer(registration.verify_email(**data.validated_data)).data)


class ResendVerificationView(PublicAuthView):
    throttle_account = _email_key("verify")
    account_throttle_rate_setting = "PASSWORD_RESET_THROTTLE_RATE"

    @extend_schema(request=s.EmailSerializer, responses={202: None})
    def post(self, request):
        data = s.EmailSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        registration.resend_verification(**data.validated_data)
        return Response(status=202)


class LoginView(PublicAuthView):
    throttle_account = _email_key("login")

    @extend_schema(request=s.LoginSerializer, responses={200: s.SessionSerializer, 202: s.MfaChallengeSerializer})
    def post(self, request):
        data = s.LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = sessions.login(**data.validated_data, **_client(request))
        if isinstance(result, sessions.MfaChallenge):
            return Response({"success": True, "data": {"mfa_required": True, "challenge": result.challenge}},
                            status=202)
        return _session(result)


class MfaLoginView(PublicAuthView):
    @staticmethod
    def throttle_account(request) -> str | None:
        raw = request.data.get("challenge") if hasattr(request.data, "get") else None
        user_id = sessions.challenge_user(challenge=str(raw)) if raw else None
        return f"mfa:{user_id}" if user_id else None

    @extend_schema(request=s.MfaLoginSerializer, responses=s.SessionSerializer)
    def post(self, request):
        data = s.MfaLoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return _session(sessions.complete_mfa_login(**data.validated_data, **_client(request)))


class RefreshView(PublicAuthView):
    @staticmethod
    def throttle_account(request) -> str | None:
        raw = request.data.get("refresh") if hasattr(request.data, "get") else None
        user_id = sessions.refresh_token_user(refresh=raw) if raw else None
        return f"refresh:{user_id}" if user_id else None

    @extend_schema(request=s.RefreshSerializer, responses=s.AccessTokenSerializer)
    def post(self, request):
        data = s.RefreshSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return ok({"access": sessions.refresh_access(**data.validated_data)})


class PasswordResetView(PublicAuthView):
    throttle_account = _email_key("reset")
    account_throttle_rate_setting = "PASSWORD_RESET_THROTTLE_RATE"

    @extend_schema(request=s.EmailSerializer, responses={202: None})
    def post(self, request):
        data = s.EmailSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        passwords.request_reset(**data.validated_data)
        return Response(status=202)


class SetPasswordView(PublicAuthView):
    """Choose a password from an invitation or reset link."""

    throttle_classes = [AuthRateThrottle]

    @extend_schema(request=s.SetPasswordSerializer, responses=s.UserSerializer)
    def post(self, request):
        data = s.SetPasswordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return ok(s.UserSerializer(passwords.set_password_from_link(**data.validated_data)).data)


class OwnAccountView(APIView):
    """Signed-in endpoints about the person's own account; the person is always the token's user."""

    throttle_classes = [AuthRateThrottle, AccountRateThrottle]

    @staticmethod
    def throttle_account(request) -> str:
        return f"own:{get_context(request).user_id}"


class ChangePasswordView(OwnAccountView):
    @extend_schema(request=s.ChangePasswordSerializer, responses=s.SessionSerializer)
    def post(self, request):
        data = s.ChangePasswordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return _session(sessions.change_password(user_id=get_context(request).user_id, **data.validated_data))


class SignOutEverywhereView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        sessions.sign_out_everywhere(user_id=get_context(request).user_id)
        return no_content()


class MeView(APIView):
    @extend_schema(responses=s.MeSerializer)
    def get(self, request):
        context = get_context(request)
        user = users.get_user(user_id=context.user_id)
        return ok(s.MeSerializer({"user": user, "role": context.role, "branch_id": context.branch_id}).data)

    @extend_schema(request=s.ProfileUpdateSerializer, responses=s.UserSerializer)
    def patch(self, request):
        data = s.ProfileUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = users.update_own_profile(user_id=get_context(request).user_id, **data.validated_data)
        return ok(s.UserSerializer(user).data)


class LoginHistoryView(APIView):
    @extend_schema(responses=s.LoginEventSerializer(many=True))
    def get(self, request):
        events = sessions.login_history(user_id=get_context(request).user_id)
        return ok(s.LoginEventSerializer(events, many=True).data)


class MfaStatusView(APIView):
    @extend_schema(responses=s.MfaStatusSerializer)
    def get(self, request):
        user = users.get_user(user_id=get_context(request).user_id)
        return ok({"enabled": mfa.is_enabled(user)})


class MfaSetupView(OwnAccountView):
    @extend_schema(request=s.PasswordConfirmSerializer, responses=s.MfaSetupSerializer)
    def post(self, request):
        data = s.PasswordConfirmSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        setup = mfa.start_setup(user_id=get_context(request).user_id, **data.validated_data)
        return ok(s.MfaSetupSerializer(setup).data)


class MfaConfirmView(OwnAccountView):
    @extend_schema(request=s.CodeSerializer, responses=s.RecoveryCodesSerializer)
    def post(self, request):
        data = s.CodeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        codes = mfa.confirm_setup(user_id=get_context(request).user_id, **data.validated_data)
        return ok({"recovery_codes": codes})


class MfaDisableView(OwnAccountView):
    @extend_schema(request=s.DisableMfaSerializer, responses={204: None})
    def post(self, request):
        data = s.DisableMfaSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        mfa.disable(user_id=get_context(request).user_id, **data.validated_data)
        return no_content()
