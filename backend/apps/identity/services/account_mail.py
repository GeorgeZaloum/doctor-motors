"""Account emails (set password, verify email, reset password, notices), in the person's language.
Sent after the transaction commits, so a rolled-back request never emails a link that does not exist."""
from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction

from ..models import User

BRAND = {"ar": "دكتور موتورز", "en": "Doctor Motors"}

TEXTS = {
    "invitation": {
        "ar": ("انضم إلى فريق دكتور موتورز", "مرحباً {name}،\n\nأُضيف لك حساب موظف في دكتور موتورز. افتح الرابط واختر "
               "كلمة السر الخاصة بك:\n{link}\n\nالرابط يُستعمل مرة واحدة وصالح {days} أيام."),
        "en": ("Join the Doctor Motors team", "Hello {name},\n\nA staff account was created for you at Doctor Motors. "
               "Open the link and choose your own password:\n{link}\n\nThe link works once and for {days} days."),
    },
    "verify_email": {
        "ar": ("أكّد بريدك الإلكتروني", "مرحباً {name}،\n\nشكراً لتسجيلك في دكتور موتورز. أكّد بريدك بفتح الرابط:\n{link}"
               "\n\nإن لم تكن أنت من سجّل فتجاهل هذه الرسالة."),
        "en": ("Confirm your email", "Hello {name},\n\nThanks for signing up at Doctor Motors. Confirm your email:\n{link}"
               "\n\nIf you did not sign up, ignore this email."),
    },
    "reset_password": {
        "ar": ("إعادة تعيين كلمة السر", "مرحباً {name}،\n\nطُلب تعيين كلمة سر جديدة لحسابك. إن كنت أنت فافتح الرابط:\n{link}"
               "\n\nوإلا فتجاهل الرسالة؛ كلمة سرك لم تتغير. الرابط صالح لساعة واحدة."),
        "en": ("Reset your password", "Hello {name},\n\nSomeone asked to set a new password for your account. If it was "
               "you, open:\n{link}\n\nOtherwise ignore this email; your password has not changed. Valid for one hour."),
    },
    "already_registered": {
        "ar": ("محاولة تسجيل ببريدك", "مرحباً {name}،\n\nحاول أحدهم إنشاء حساب جديد ببريدك، لكن لديك حساباً بالفعل. "
               "ادخل من {login}، أو اطلب إعادة تعيين كلمة السر إن نسيتها."),
        "en": ("Sign-up attempt with your email", "Hello {name},\n\nSomeone tried to create an account with your email, "
               "but you already have one. Sign in at {login}, or reset your password if you forgot it."),
    },
    "customer_welcome": {
        "ar": ("أهلاً بك في دكتور موتورز", "مرحباً {name}،\n\nأنشأ لك فريقنا حساباً لمتابعة صفقتك وفواتيرك. افتح الرابط "
               "واختر كلمة السر الخاصة بك:\n{link}\n\nالرابط يُستعمل مرة واحدة وصالح {days} أيام."),
        "en": ("Welcome to Doctor Motors", "Hello {name},\n\nOur team created an account for you to follow your deal "
               "and invoices. Open the link and choose your own password:\n{link}\n\nThe link works once and for "
               "{days} days."),
    },
    "staff_role_granted": {
        "ar": ("صلاحية جديدة في دكتور موتورز", "مرحباً {name}،\n\nأصبح لحسابك دور موظف ({role}). ادخل بكلمة سرك "
               "المعتادة من {login}."),
        "en": ("New role at Doctor Motors", "Hello {name},\n\nYour account now has a staff role ({role}). Sign in with "
               "your usual password at {login}."),
    },
}

PAGES = {
    "invitation": "accept-invitation",
    "customer_welcome": "accept-invitation",
    "verify_email": "verify-email",
    "reset_password": "reset-password",
}


def _language(user: User) -> str:
    return "en" if user.preferred_language == "en" else "ar"


def send(*, user: User, kind: str, token: str | None = None, **extra) -> None:
    lang = _language(user)
    subject, body = TEXTS[kind][lang]
    base = settings.FRONTEND_URL.rstrip("/")
    values = {
        "name": user.full_name,
        "link": f"{base}/{lang}/{PAGES[kind]}?token={token}" if token else "",
        "login": f"{base}/{lang}/login",
        "days": settings.INVITATION_TTL_DAYS,
        **extra,
    }
    message = EmailMessage(subject=f"{subject} | {BRAND[lang]}", body=body.format(**values),
                           from_email=settings.DEFAULT_FROM_EMAIL, to=[user.email])
    transaction.on_commit(message.send)
