import re

from django.core.exceptions import ValidationError


class ComplexityValidator:
    """Password must have a lowercase letter, an uppercase letter, a number and a special character."""

    def validate(self, password, user=None):
        missing = []
        if not re.search(r"[a-z]", password):
            missing.append("a lowercase letter")
        if not re.search(r"[A-Z]", password):
            missing.append("an uppercase letter")
        if not re.search(r"[0-9]", password):
            missing.append("a number")
        if not re.search(r"[^A-Za-z0-9\s]", password):
            missing.append("a special character (like ! @ # $ %)")
        if missing:
            raise ValidationError(
                "Your password must also contain " + ", ".join(missing) + ".",
                code="password_too_simple",
            )

    def get_help_text(self):
        return "Your password must contain a lowercase letter, an uppercase letter, a number, and a special character."