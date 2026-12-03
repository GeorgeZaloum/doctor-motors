from rest_framework import serializers

from ..models import CustomerDocument, CustomerProfile, DocumentKind, Language, LoginEvent, StaffAssignment, User
from ..roles import STAFF_ROLE_CHOICES

PASSWORD = {"write_only": True, "trim_whitespace": False, "max_length": 128}


class SignUpSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(**PASSWORD)
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    preferred_language = serializers.ChoiceField(choices=Language.choices, required=False, default=Language.ARABIC)


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128)


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(**PASSWORD)


class MfaLoginSerializer(serializers.Serializer):
    challenge = serializers.CharField(max_length=500)
    code = serializers.CharField(max_length=20)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class AccessTokenSerializer(serializers.Serializer):
    access = serializers.CharField()


class SetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128)
    password = serializers.CharField(**PASSWORD)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(**PASSWORD)
    new_password = serializers.CharField(**PASSWORD)


class PasswordConfirmSerializer(serializers.Serializer):
    password = serializers.CharField(**PASSWORD)


class CodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)


class DisableMfaSerializer(serializers.Serializer):
    password = serializers.CharField(**PASSWORD)
    code = serializers.CharField(max_length=20)


class MfaSetupSerializer(serializers.Serializer):
    secret = serializers.CharField()
    provisioning_uri = serializers.CharField()


class RecoveryCodesSerializer(serializers.Serializer):
    recovery_codes = serializers.ListField(child=serializers.CharField())


class MfaStatusSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()


class UserSerializer(serializers.ModelSerializer):
    email_verified = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "preferred_language", "email_verified"]

    def get_email_verified(self, user) -> bool:
        return user.email_verified_at is not None


class SessionSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    role = serializers.CharField()
    branch_id = serializers.IntegerField(allow_null=True)
    user = UserSerializer()


class MfaChallengeSerializer(serializers.Serializer):
    mfa_required = serializers.BooleanField(default=True)
    challenge = serializers.CharField()


class MeSerializer(serializers.Serializer):
    user = UserSerializer()
    role = serializers.CharField()
    branch_id = serializers.IntegerField(allow_null=True)


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    preferred_language = serializers.ChoiceField(choices=Language.choices, required=False)


class LoginEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoginEvent
        fields = ["at", "succeeded", "ip_address", "user_agent"]


class CustomerProfileSerializer(serializers.ModelSerializer):
    license_verified = serializers.SerializerMethodField()

    class Meta:
        model = CustomerProfile
        fields = ["national_id", "date_of_birth", "city", "address", "driving_license_number",
                  "driving_license_expiry", "license_verified", "license_verified_at"]
        read_only_fields = ["license_verified_at"]

    def get_license_verified(self, record) -> bool:
        return record.license_verified_at is not None


class CustomerProfileUpdateSerializer(serializers.Serializer):
    national_id = serializers.CharField(max_length=32, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    city = serializers.CharField(max_length=80, required=False, allow_blank=True)
    address = serializers.CharField(max_length=250, required=False, allow_blank=True)
    driving_license_number = serializers.CharField(max_length=40, required=False, allow_blank=True)
    driving_license_expiry = serializers.DateField(required=False, allow_null=True)


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerDocument
        fields = ["id", "kind", "created_at"]


class DocumentUploadSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=DocumentKind.choices)
    file = serializers.FileField()


class CustomerSummarySerializer(serializers.ModelSerializer):
    """What staff see of a customer: business data, never credentials or security data."""

    profile = CustomerProfileSerializer(source="customer_profile", read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "preferred_language", "is_active", "date_joined", "profile"]


class SearchSerializer(serializers.Serializer):
    search = serializers.CharField(required=False, max_length=100)


class StaffSerializer(serializers.ModelSerializer):
    """The admin's view of a staff member: who, which role, where, active or not. No security data."""

    user_id = serializers.IntegerField(source="user.id")
    email = serializers.EmailField(source="user.email")
    full_name = serializers.CharField(source="user.full_name")
    phone = serializers.CharField(source="user.phone")
    is_active = serializers.BooleanField(source="user.is_active")
    invitation_pending = serializers.SerializerMethodField()

    class Meta:
        model = StaffAssignment
        fields = ["user_id", "email", "full_name", "phone", "role", "branch_id", "is_active", "invitation_pending",
                  "created_at"]

    def get_invitation_pending(self, assignment) -> bool:
        return not assignment.user.has_usable_password()


class StaffFilterSerializer(SearchSerializer):
    role = serializers.ChoiceField(choices=STAFF_ROLE_CHOICES, required=False)
    branch_id = serializers.IntegerField(required=False, min_value=1)


class StaffInviteSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(choices=STAFF_ROLE_CHOICES)
    branch_id = serializers.IntegerField(required=False, allow_null=True, min_value=1, default=None)


class StaffChangeSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=STAFF_ROLE_CHOICES)
    branch_id = serializers.IntegerField(required=False, allow_null=True, min_value=1, default=None)


class AccountStatusSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    is_active = serializers.BooleanField()


class WalkInSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")


class WalkInResultSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    created = serializers.BooleanField()
