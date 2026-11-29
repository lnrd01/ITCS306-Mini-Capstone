import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from core.models import ContactMessage, Order, OrderItem, Product
from utils.cart import Cart
from utils.http import read_json
from utils.permissions import login_api, staff_api

PHONE_RE = re.compile(r"^[0-9+()\-\s]{7,20}$")


def _error(message, status=400, **extra):
    return JsonResponse({"ok": False, "message": message, **extra}, status=status)


@require_POST
def contact(request):
    """POST /api/contact/  {name, email, phone?, message}"""
    data = read_json(request)
    if data is None:
        return _error("Invalid request.")

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    phone = str(data.get("phone", "")).strip()
    message = str(data.get("message", "")).strip()

    errors = {}
    if not name:
        errors["name"] = "Please enter your name."
    elif len(name) > 100:
        errors["name"] = "Name is too long (100 characters max)."

    if not email:
        errors["email"] = "Please enter your email address."
    else:
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = "Enter a valid email address."

    if phone and not PHONE_RE.match(phone):
        errors["phone"] = "Enter a valid phone number or leave it blank."

    if len(message) < 5:
        errors["message"] = "Please write a short message (at least 5 characters)."
    elif len(message) > 2000:
        errors["message"] = "Message is too long (2000 characters max)."

    if errors:
        return _error("Please fix the highlighted fields.", errors=errors)

    ContactMessage.objects.create(name=name, email=email, phone=phone, message=message)
    return JsonResponse({"ok": True, "message": "Thanks! We got your message and will reply soon."})


@require_GET
def product_list(request):
    """GET /api/products/?q=hammer"""
    products = Product.objects.filter(is_active=True)
    q = request.GET.get("q", "").strip()
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    return JsonResponse(
        {
            "ok": True,
            "products": [
                {"id": p.pk, "name": p.name, "price": str(p.price), "stock": p.stock}
                for p in products
            ],
        }
    )


def _product_and_quantity(request, default_quantity=1):
    """Read {product_id, quantity} from the JSON body. Returns (product, quantity, error_response)."""
    data = read_json(request)
    if data is None:
        return None, None, _error("Invalid request.")
    try:
        product = Product.objects.get(pk=int(data.get("product_id")), is_active=True)
    except (TypeError, ValueError, Product.DoesNotExist):
        return None, None, _error("Product not found.", status=404)
    try:
        quantity = int(data.get("quantity", default_quantity))
    except (TypeError, ValueError):
        return None, None, _error("Quantity must be a number.")
    return product, quantity, None


@require_POST
@login_api
def cart_add(request):
    """POST /api/cart/add/  {product_id, quantity?}"""
    product, quantity, error = _product_and_quantity(request)
    if error:
        return error
    if quantity < 1:
        return _error("Quantity must be at least 1.")
    cart = Cart(request)
    wanted = cart.quantity(product) + quantity
    if product.stock == 0:
        return _error(f"{product.name} is out of stock.")
    if wanted > product.stock:
        return _error(f"Only {product.stock} of {product.name} in stock.")
    cart.set(product, wanted)
    return JsonResponse({"ok": True, "count": cart.count(), "message": f"Added {product.name} to your cart."})


@require_POST
@login_api
def cart_update(request):
    """POST /api/cart/update/  {product_id, quantity}  (quantity 0 removes the item)"""
    product, quantity, error = _product_and_quantity(request, default_quantity=1)
    if error:
        return error
    if quantity < 0:
        return _error("Quantity cannot be negative.")
    if quantity > product.stock:
        return _error(f"Only {product.stock} of {product.name} in stock.")
    cart = Cart(request)
    cart.set(product, quantity)
    return JsonResponse({"ok": True, "count": cart.count()})


@require_POST
@login_api
def cart_remove(request):
    """POST /api/cart/remove/  {product_id}"""
    product, _, error = _product_and_quantity(request)
    if error:
        return error
    cart = Cart(request)
    cart.remove(product)
    return JsonResponse({"ok": True, "count": cart.count()})


@require_POST
@login_api
def checkout(request):
    """POST /api/checkout/  {name, email, phone, address, notes?}"""
    data = read_json(request)
    if data is None:
        return _error("Invalid request.")

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    phone = str(data.get("phone", "")).strip()
    address = str(data.get("address", "")).strip()
    notes = str(data.get("notes", "")).strip()

    errors = {}
    if not name:
        errors["name"] = "Please enter your name."
    elif len(name) > 100:
        errors["name"] = "Name is too long (100 characters max)."
    if not email:
        errors["email"] = "Please enter your email address."
    else:
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = "Enter a valid email address."
    if not phone:
        errors["phone"] = "Please enter a phone number so we can reach you."
    elif not PHONE_RE.match(phone):
        errors["phone"] = "Enter a valid phone number."
    if len(address) < 5:
        errors["address"] = "Please enter your delivery address."
    if len(notes) > 1000:
        errors["notes"] = "Notes are too long (1000 characters max)."
    if errors:
        return _error("Please fix the highlighted fields.", errors=errors)

    cart = Cart(request)
    rows, _ = cart.rows()
    if not rows:
        return _error("Your cart is empty.")

    with transaction.atomic():
        # Lock the products so two buyers cannot take the same last item.
        locked = {
            p.pk: p
            for p in Product.objects.select_for_update().filter(pk__in=[r["product"].pk for r in rows])
        }
        for row in rows:
            product = locked[row["product"].pk]
            if row["quantity"] > product.stock:
                return _error(f"Only {product.stock} of {product.name} left. Please update your cart.")

        total = sum(locked[r["product"].pk].price * r["quantity"] for r in rows)
        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            customer_name=name,
            email=email,
            phone=phone,
            address=address,
            notes=notes,
            total=total,
        )
        for row in rows:
            product = locked[row["product"].pk]
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                unit_price=product.price,
                quantity=row["quantity"],
            )
            product.stock -= row["quantity"]
            product.save(update_fields=["stock"])

    cart.clear()
    request.session["last_order_id"] = order.pk
    return JsonResponse({"ok": True, "redirect": reverse("order_success", args=[order.pk])})


@require_GET
@staff_api
def admin_notifications(request):
    """GET /api/admin/notifications/  (staff only) - polled by the dashboard."""
    unseen = Order.objects.filter(is_seen=False)
    latest = unseen.first()
    return JsonResponse(
        {
            "ok": True,
            "new_orders": unseen.count(),
            "unread_messages": ContactMessage.objects.filter(is_read=False).count(),
            "low_stock": Product.objects.filter(is_active=True, stock__lte=settings.LOW_STOCK_THRESHOLD).count(),
            "latest_order": (
                {
                    "id": latest.pk,
                    "number": latest.number,
                    "customer": latest.customer_name,
                    "total": str(latest.total),
                }
                if latest
                else None
            ),
        }
    )


@require_POST
@staff_api
def admin_stock(request):
    """POST /api/admin/stock/  {product_id, stock}  (staff only)"""
    data = read_json(request)
    if data is None:
        return _error("Invalid request.")
    try:
        product = Product.objects.get(pk=int(data.get("product_id")))
        stock = int(data.get("stock"))
    except (TypeError, ValueError, Product.DoesNotExist):
        return _error("Product or stock value is not valid.")
    if stock < 0:
        return _error("Stock cannot be negative.")
    product.stock = stock
    product.save(update_fields=["stock"])
    return JsonResponse({"ok": True, "stock": product.stock, "low": product.is_low_stock})