"""Editable page content.

Every text/image an admin can change is listed in fields(). The shop shows the saved
value from the PageContent table, or the default here if nothing was saved.
"""
from django.conf import settings
from django.templatetags.static import static

from core.models import PageContent

TEXT, AREA, IMAGE = "text", "textarea", "image"

PAGES = {
    "home": "Home",
    "about": "About",
    "contact": "Contact",
    "payment": "Payment details",
    "site": "Navbar & footer",
}

PAGE_URL_NAMES = {"home": "home", "about": "about", "contact": "contact", "payment": "products", "site": "home"}


def fields():
    return [
        # Home
        {"key": "home.hero_title", "page": "home", "label": "Hero title", "kind": TEXT, "default": "Tools for every job"},
        {"key": "home.hero_text", "page": "home", "label": "Hero text", "kind": AREA,
         "default": "Hammers, wrenches, pliers and power tools from brands you can trust. Find what you need, add it to your cart, and get back to building."},
        {"key": "home.shop_button", "page": "home", "label": "Shop button text", "kind": TEXT, "default": "Shop now"},
        {"key": "home.contact_button", "page": "home", "label": "Contact button text", "kind": TEXT, "default": "Contact us"},
        {"key": "home.hero_image", "page": "home", "label": "Hero image", "kind": IMAGE, "default": "img/hero-tools.png"},
        # About
        {"key": "about.eyebrow", "page": "about", "label": "Small heading", "kind": TEXT, "default": "About us"},
        {"key": "about.title", "page": "about", "label": "Title", "kind": TEXT, "default": "Built for people who build"},
        {"key": "about.text", "page": "about", "label": "Description", "kind": AREA,
         "default": "Tool Haven is a hardware shop for homeowners, tradespeople and weekend fixers. We stock reliable tools at fair prices and keep the shelves ready when you need them."},
        {"key": "about.tile1", "page": "about", "label": "Tile 1 label", "kind": TEXT, "default": "Expert advice"},
        {"key": "about.tile2", "page": "about", "label": "Tile 2 label", "kind": TEXT, "default": "24/7 support"},
        {"key": "about.tile3", "page": "about", "label": "Tile 3 label", "kind": TEXT, "default": "Customer first"},
        {"key": "about.tile4", "page": "about", "label": "Tile 4 label", "kind": TEXT, "default": "Quality tools"},
        {"key": "about.image", "page": "about", "label": "About photo", "kind": IMAGE, "default": "img/about-tools.png"},
        # Contact
        {"key": "contact.title", "page": "contact", "label": "Title", "kind": TEXT, "default": "Contact Us"},
        {"key": "contact.intro", "page": "contact", "label": "Intro text", "kind": AREA,
         "default": "Questions about an order, a tool or a price? Send us a message and we'll get back to you."},
        {"key": "contact.address", "page": "contact", "label": "Address", "kind": TEXT, "default": settings.SITE_ADDRESS},
        {"key": "contact.phone", "page": "contact", "label": "Phone number", "kind": TEXT, "default": settings.SITE_PHONE},
        {"key": "contact.email", "page": "contact", "label": "Email address", "kind": TEXT, "default": settings.SITE_EMAIL},
        {"key": "contact.form_title", "page": "contact", "label": "Form title", "kind": TEXT, "default": "Get in Touch"},
        {"key": "contact.form_intro", "page": "contact", "label": "Form intro", "kind": AREA,
         "default": "Have a question or feedback? Fill out the form below and let us know how we can help."},
        # Payment details (shown to buyers who pay by GCash or bank transfer)
        {"key": "payment.gcash_name", "page": "payment", "label": "GCash account name", "kind": TEXT, "default": "Your GCash account name"},
        {"key": "payment.gcash_number", "page": "payment", "label": "GCash number", "kind": TEXT, "default": "09XX - XXX - XXXX"},
        {"key": "payment.gcash_qr", "page": "payment", "label": "GCash QR code (optional)", "kind": IMAGE, "default": None},
        {"key": "payment.bank_name", "page": "payment", "label": "Bank name", "kind": TEXT, "default": "Your Bank"},
        {"key": "payment.bank_account_name", "page": "payment", "label": "Bank account name", "kind": TEXT, "default": "Your Account Name"},
        {"key": "payment.bank_account_number", "page": "payment", "label": "Bank account number", "kind": TEXT, "default": "0000 0000 0000"},
        {"key": "payment.instructions", "page": "payment", "label": "Instructions for buyers", "kind": AREA,
         "default": "Send the exact amount, then enter your reference number and upload a screenshot of your receipt. We will check it and start processing your order."},
        # Site-wide
        {"key": "site.name", "page": "site", "label": "Shop name", "kind": TEXT, "default": settings.SITE_NAME},
        {"key": "site.logo", "page": "site", "label": "Logo", "kind": IMAGE, "default": "img/logo.png"},
    ]


def field_map():
    return {f["key"]: f for f in fields()}


def _stored(request):
    """All saved rows, loaded once per request."""
    cache = getattr(request, "_content_cache", None)
    if cache is None:
        cache = {row.key: row for row in PageContent.objects.all()}
        request._content_cache = cache
    return cache


def get_text(request, key):
    row = _stored(request).get(key)
    if row and row.text.strip():
        return row.text
    field = field_map().get(key)
    return field["default"] if field else ""


def get_image_url(request, key):
    row = _stored(request).get(key)
    if row and row.image:
        return row.image.url
    field = field_map().get(key)
    if not field or not field["default"]:
        return ""
    return static(field["default"])