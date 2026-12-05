import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.urls import reverse
from django.utils.timesince import timesince
from django.views.decorators.http import require_GET, require_POST

from core.models import ContactMessage, Notification, Order, OrderItem, Product, ReturnRequest
from utils.cart import Cart, parse_ids
from utils.content import get_text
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
    method = str(data.get("payment_method", "")).strip().upper()
    delivery = str(data.get("delivery_method", "DELIVERY")).strip().upper()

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
    if delivery not in Order.DeliveryMethod.values:
        errors["delivery_method"] = "Please choose delivery or pick up."
    elif delivery == Order.DeliveryMethod.DELIVERY and len(address) < 5:
        errors["address"] = "Please enter your delivery address."
    if len(notes) > 1000:
        errors["notes"] = "Notes are too long (1000 characters max)."
    if method not in Order.PaymentMethod.values:
        errors["payment_method"] = "Please choose how you want to pay."
    if errors:
        return _error("Please fix the highlighted fields.", errors=errors)

    if delivery == Order.DeliveryMethod.PICKUP:
        # Keep a copy of the store address as it was when the order was placed.
        address = f"Pick up at our store: {get_text(request, 'contact.address')}"

    cart = Cart(request)
    raw_items = str(data.get("items", "")).strip()
    only = parse_ids(raw_items) if raw_items else None  # None = every item in the cart
    rows, _ = cart.rows(only=only)
    if not rows:
        return _error("Your cart is empty." if only is None else "The selected items are no longer in your cart.")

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
            delivery_method=delivery,
            payment_method=method,
            # Online payments only reach the admin once the buyer submits proof of payment.
            payment_status=(
                Order.PaymentStatus.COD if method == Order.PaymentMethod.COD else Order.PaymentStatus.UNPAID
            ),
            is_seen=method != Order.PaymentMethod.COD,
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

    if only is None:
        cart.clear()
    else:
        cart.remove_many([row["product"].pk for row in rows])  # the items you did not select stay
    request.session["last_order_id"] = order.pk
    if order.needs_online_payment:
        return JsonResponse({"ok": True, "redirect": reverse("order_payment", args=[order.pk])})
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
                    "payment_status": latest.payment_status,
                    "status": latest.status,
                    "return_requested": latest.return_requests.filter(
                        status=ReturnRequest.Status.REQUESTED
                    ).exists(),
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


@require_GET
@login_api
def notifications(request):
    """GET /api/notifications/  - items for the bell button.

    Staff also get live alerts (new orders, payments to verify, low stock, unread messages).
    """
    user = request.user
    items = []

    if user.is_staff:
        def alert(key, count, singular, plural, url):
            if count:
                items.append(
                    {"id": key, "message": f"{count} {singular if count == 1 else plural}", "url": url, "is_read": False, "time": ""}
                )

        alert("orders", Order.objects.filter(is_seen=False).count(), "new order", "new orders", reverse("manage_orders"))
        alert(
            "payments",
            Order.objects.filter(payment_status=Order.PaymentStatus.SUBMITTED).count(),
            "payment waiting to be verified",
            "payments waiting to be verified",
            reverse("manage_orders") + "?payment=submitted",
        )
        alert(
            "refunds",
            Order.objects.filter(payment_status=Order.PaymentStatus.REFUND_DUE).count(),
            "refund to send",
            "refunds to send",
            reverse("manage_orders") + "?payment=refund_due",
        )
        alert(
            "returns",
            ReturnRequest.objects.filter(status=ReturnRequest.Status.REQUESTED).count(),
            "return/refund request",
            "return/refund requests",
            reverse("manage_orders") + "?returns=requested",
        )
        alert(
            "stock",
            Product.objects.filter(is_active=True, stock__lte=settings.LOW_STOCK_THRESHOLD).count(),
            "product low on stock",
            "products low on stock",
            reverse("manage_products"),
        )
        alert(
            "messages",
            ContactMessage.objects.filter(is_read=False).count(),
            "unread message",
            "unread messages",
            reverse("manage_messages"),
        )

    for n in Notification.objects.filter(user=user)[:10]:
        items.append(
            {"id": n.pk, "message": n.message, "url": n.url, "is_read": n.is_read, "time": timesince(n.created_at) + " ago"}
        )

    return JsonResponse({"ok": True, "unread": sum(1 for i in items if not i["is_read"]), "items": items})


@require_POST
@login_api
def notifications_read(request):
    """POST /api/notifications/read/  - mark all of the user's updates as read."""
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({"ok": True})