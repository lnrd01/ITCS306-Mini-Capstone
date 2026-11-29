from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.urls import reverse


def staff_required(view):
    """Page views: send guests to log in, refuse logged-in users who are not staff."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), login_url="login")
        if not (request.user.is_active and request.user.is_staff):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def staff_api(view):
    """API views: JSON 403 for anyone who is not staff."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not (request.user.is_authenticated and request.user.is_staff):
            return JsonResponse({"ok": False, "message": "Staff only."}, status=403)
        return view(request, *args, **kwargs)

    return wrapper


def login_api(view):
    """API views: JSON 401 (with the login page URL) for visitors who are not logged in."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {"ok": False, "message": "Please log in to continue.", "login_url": reverse("login")},
                status=401,
            )
        return view(request, *args, **kwargs)

    return wrapper