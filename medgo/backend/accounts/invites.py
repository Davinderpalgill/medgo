"""One-time setup links: how a new person sets their own password on first sign-in.

The code is Django's password-reset token, so it expires (PASSWORD_RESET_TIMEOUT) and stops working
the moment a password is set. Whoever adds the person sees the link and it is emailed too, so
knowing someone's email address alone is not enough to claim their account.
"""
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail


def make_invite(user):
    code = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_URL}/setup?email={quote(user.email)}&code={code}"
    return {"setup_code": code, "setup_link": link}


def send_invite(user, invite):
    send_mail(
        "Set your MedGO password",
        f"Hello {user.display_name},\n\nOpen this link to choose your MedGO password:\n"
        f"{invite['setup_link']}\n\nThen sign in with {user.email}. The link works for 3 days.",
        settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True,
    )
