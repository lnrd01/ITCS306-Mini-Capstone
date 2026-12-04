from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Send a test email to check that the email settings in .env work."

    def add_arguments(self, parser):
        parser.add_argument("to", help="The email address to send the test to")

    def handle(self, *args, **options):
        if settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
            self.stdout.write(
                self.style.WARNING(
                    "TEST MODE: EMAIL_HOST_USER is empty in .env, so the email below is only "
                    "printed here. It is NOT sent to a real inbox."
                )
            )
        else:
            self.stdout.write(f"Sending from {settings.DEFAULT_FROM_EMAIL} through {settings.EMAIL_HOST}...")

        try:
            send_mail(
                "Tool Haven test email",
                "It works! This is a test email from your Tool Haven system.",
                settings.DEFAULT_FROM_EMAIL,
                [options["to"]],
            )
        except Exception as exc:
            hint = ""
            if "535" in str(exc) or "Username and Password" in str(exc):
                hint = (
                    "\nGmail did not accept the login. Use a 16-letter App Password (not your normal "
                    "Gmail password), and type it in .env without spaces."
                )
            raise CommandError(f"Could not send the email: {exc}{hint}")

        self.stdout.write(self.style.SUCCESS(f"Done. Check the inbox (and Spam) of {options['to']}."))