from django.urls import path

from . import auth_views as auth
from . import customer_views as customers
from . import staff_views as staff

auth_urls = [
    path("signup/", auth.SignUpView.as_view(), name="auth-signup"),
    path("verify-email/", auth.VerifyEmailView.as_view(), name="auth-verify-email"),
    path("verify-email/resend/", auth.ResendVerificationView.as_view(), name="auth-verify-resend"),
    path("login/", auth.LoginView.as_view(), name="auth-login"),
    path("login/mfa/", auth.MfaLoginView.as_view(), name="auth-login-mfa"),
    path("refresh/", auth.RefreshView.as_view(), name="auth-refresh"),
    path("password/reset/", auth.PasswordResetView.as_view(), name="auth-password-reset"),
    path("password/set/", auth.SetPasswordView.as_view(), name="auth-password-set"),
    path("password/change/", auth.ChangePasswordView.as_view(), name="auth-password-change"),
    path("sign-out-everywhere/", auth.SignOutEverywhereView.as_view(), name="auth-sign-out-everywhere"),
    path("me/", auth.MeView.as_view(), name="auth-me"),
    path("me/login-history/", auth.LoginHistoryView.as_view(), name="auth-login-history"),
    path("mfa/", auth.MfaStatusView.as_view(), name="auth-mfa"),
    path("mfa/setup/", auth.MfaSetupView.as_view(), name="auth-mfa-setup"),
    path("mfa/confirm/", auth.MfaConfirmView.as_view(), name="auth-mfa-confirm"),
    path("mfa/disable/", auth.MfaDisableView.as_view(), name="auth-mfa-disable"),
]

customer_urls = [
    path("me/profile/", customers.MyProfileView.as_view(), name="customer-my-profile"),
    path("me/documents/", customers.MyDocumentListView.as_view(), name="customer-my-documents"),
    path("me/documents/<int:document_id>/", customers.MyDocumentDetailView.as_view(), name="customer-my-document"),
    path("me/documents/<int:document_id>/file/", customers.MyDocumentFileView.as_view(),
         name="customer-my-document-file"),
    path("", customers.CustomerDirectoryView.as_view(), name="customer-directory"),
    path("<int:user_id>/", customers.CustomerDetailView.as_view(), name="customer-detail"),
    path("<int:user_id>/documents/", customers.CustomerDocumentListView.as_view(), name="customer-documents"),
    path("<int:user_id>/documents/<int:document_id>/file/", customers.CustomerDocumentFileView.as_view(),
         name="customer-document-file"),
    path("<int:user_id>/verify-license/", customers.VerifyLicenseView.as_view(), name="customer-verify-license"),
]

staff_urls = [
    path("", staff.StaffListView.as_view(), name="staff-list"),
    path("<int:user_id>/", staff.StaffDetailView.as_view(), name="staff-detail"),
    path("accounts/<int:user_id>/suspend/", staff.AccountSuspendView.as_view(), name="account-suspend"),
    path("accounts/<int:user_id>/restore/", staff.AccountRestoreView.as_view(), name="account-restore"),
]
