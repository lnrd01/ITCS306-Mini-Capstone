from django.conf import settings

from core.models import ContactMessage, Order
from utils.cart import Cart
from utils.content import get_image_url, get_text


def site(request):
    """Site details, cart count and (for staff) notification counts, in every template."""
    data = {
        "site_name": get_text(request, "site.name"),
        "site_logo": get_image_url(request, "site.logo"),
        "site_address": get_text(request, "contact.address"),
        "site_phone": get_text(request, "contact.phone"),
        "site_email": get_text(request, "contact.email"),
        "cart_count": Cart(request).count(),
        "email_test_mode": settings.EMAIL_BACKEND.endswith("console.EmailBackend"),
        "new_order_count": 0,
        "unread_message_count": 0,
    }
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and user.is_staff:
        data["new_order_count"] = Order.objects.filter(is_seen=False).count()
        data["unread_message_count"] = ContactMessage.objects.filter(is_read=False).count()
    return data