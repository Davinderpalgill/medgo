import getpass
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User


class Command(BaseCommand):
    help = "Create the first admin (use this instead of seed_demo in production). Prompts for the password."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--first-name", default="")
        parser.add_argument("--last-name", default="")

    def handle(self, *args, email, first_name, last_name, **options):
        email = email.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise CommandError(f"{email} already exists.")
        password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Password: ")
        try:
            validate_password(password)
        except ValidationError as e:
            raise CommandError(" ".join(e.messages))
        username, n = email.split("@")[0], 1
        while User.objects.filter(username=username).exists():
            n += 1
            username = f"{email.split('@')[0]}{n}"
        User.objects.create_user(
            username=username, email=email, password=password, role=User.Role.ADMIN,
            first_name=first_name, last_name=last_name,
        )
        self.stdout.write(self.style.SUCCESS(f"Admin {email} created. Sign in with that email."))
