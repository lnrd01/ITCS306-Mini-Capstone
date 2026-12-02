"""Staff-only management pages: dashboard, products, orders, messages, page content."""
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import F, Max, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import ContactMessage, Order, PageContent, Product, ReturnRequest
from utils.content import PAGE_URL_NAMES, PAGES, fields, get_image_url, get_text
from utils.notify import notify
from utils.orders import cancel_order
from utils.permissions import staff_required

from .forms import ProductForm


@staff_required
def dashboard(request):
    threshold = settings.LOW_STOCK_THRESHOLD
    products = Product.objects.filter(is_active=True)
    orders = Order.objects.all()

    stats = {
        "new_orders": orders.filter(is_seen=False).count(),
        "pending": orders.filter(status=Order.Status.PENDING).count(),
        "revenue": orders.exclude(status=Order.Status.CANCELLED).aggregate(s=Sum("total"))["s"] or 0,
        "products": products.count(),
        "low_stock": products.filter(stock__gt=0, stock__lte=threshold).count(),
        "out_of_stock": products.filter(stock=0).count(),
        "unread_messages": ContactMessage.objects.filter(is_read=False).count(),
        "to_verify": orders.filter(payment_status=Order.PaymentStatus.SUBMITTED).count(),
        "refunds_due": orders.filter(payment_status=Order.PaymentStatus.REFUND_DUE).count(),
        "return_requests": ReturnRequest.objects.filter(status=ReturnRequest.Status.REQUESTED).count(),
    }

    top = products.aggregate(m=Max("stock"))["m"] or 1
    stock_watch = list(products.order_by("stock", "name")[:8])
    for p in stock_watch:
        p.bar = min(100, round(p.stock / max(top, 1) * 100))

    return render(
        request,
        "private/dashboard.html",
        {
            "stats": stats,
            "stock_watch": stock_watch,
            "recent_orders": orders.prefetch_related("items")[:6],
            "threshold": threshold,
        },
    )


@staff_required
def products_list(request):
    items = Product.objects.all()
    q = request.GET.get("q", "").strip()
    if q:
        items = items.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(category__icontains=q))
    return render(request, "private/products.html", {"products": items, "q": q})


@staff_required
def product_edit(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk else None
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        messages.success(request, f'Saved "{saved.name}".')
        return redirect("manage_products")
    categories = Product.objects.exclude(category="").order_by("category").values_list("category", flat=True).distinct()
    return render(request, "private/product_form.html", {"form": form, "product": product, "categories": categories})


@staff_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    name = product.name
    product.delete()
    messages.success(request, f'Deleted "{name}". Past orders keep their item names.')
    return redirect("manage_products")


@staff_required
def orders_list(request):
    status = request.GET.get("status", "")
    payment = request.GET.get("payment", "")
    returns = request.GET.get("returns", "")
    orders = Order.objects.prefetch_related("items")
    if status in dict(Order.Status.choices):
        orders = orders.filter(status=status)
    else:
        status = ""
    if payment in ("submitted", "refund_due"):
        orders = orders.filter(payment_status=payment)
    else:
        payment = ""
    if returns == "requested":
        orders = orders.filter(return_requests__status=ReturnRequest.Status.REQUESTED).distinct()
    else:
        returns = ""
    return render(
        request,
        "private/orders.html",
        {
            "orders": orders,
            "status": status,
            "payment": payment,
            "returns": returns,
            "statuses": Order.Status.choices,
            "to_verify": Order.objects.filter(payment_status=Order.PaymentStatus.SUBMITTED).count(),
            "refunds_due": Order.objects.filter(payment_status=Order.PaymentStatus.REFUND_DUE).count(),
            "return_requests": ReturnRequest.objects.filter(status=ReturnRequest.Status.REQUESTED).count(),
        },
    )


@staff_required
@require_POST
def orders_mark_seen(request):
    Order.objects.filter(is_seen=False).update(is_seen=True)
    messages.success(request, "All orders marked as seen.")
    return redirect("manage_orders")


@staff_required
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items", "return_requests__lines"), pk=pk)
    Pay = Order.PaymentStatus
    Ret = ReturnRequest.Status

    if request.method == "POST":
        action = request.POST.get("action", "status")
        back = redirect("manage_order", pk=order.pk)
        order_url = reverse("order_success", args=[order.pk])

        # Refunds can be needed on cancelled or completed orders too.
        if action == "mark_refunded":
            if order.payment_status != Pay.REFUND_DUE:
                messages.error(request, "There is no refund due on this order.")
            else:
                order.payment_status = Pay.REFUNDED
                order.save(update_fields=["payment_status"])
                notify(order.user, f"Your refund for order {order.number} was sent. Thank you!", order_url)
                messages.success(request, "Marked as refunded.")
            return back

        if action in ("return_approve", "return_reject", "return_refunded"):
            try:
                ret = ReturnRequest.objects.get(pk=int(request.POST.get("return_id", "")), order=order)
            except (ValueError, ReturnRequest.DoesNotExist):
                raise Http404
            note = request.POST.get("note", "").strip()[:300]

            if action == "return_approve" and ret.status == Ret.REQUESTED:
                ret.status = Ret.APPROVED
                ret.admin_note = note
                ret.save(update_fields=["status", "admin_note", "updated_at"])
                if ret.kind == ReturnRequest.Kind.RETURN:
                    next_step = "Please send the items back. We will contact you with the details."
                else:
                    next_step = "We will send your refund soon."
                notify(order.user, f"Your return/refund request for order {order.number} was approved. {next_step}", order_url)
                messages.success(request, "Request approved. The buyer was notified.")
            elif action == "return_reject" and ret.status in (Ret.REQUESTED, Ret.APPROVED):
                ret.status = Ret.REJECTED
                ret.admin_note = note
                ret.save(update_fields=["status", "admin_note", "updated_at"])
                reason = f" Reason: {note}." if note else ""
                notify(order.user, f"Your return/refund request for order {order.number} was not approved.{reason}", order_url)
                messages.success(request, "Request rejected. The buyer was notified.")
            elif action == "return_refunded" and ret.status in (Ret.REQUESTED, Ret.APPROVED):
                with transaction.atomic():
                    ret.status = Ret.REFUNDED
                    ret.admin_note = note or ret.admin_note
                    ret.save(update_fields=["status", "admin_note", "updated_at"])
                    if request.POST.get("restock"):
                        for line in ret.lines.all():
                            if line.product_id:
                                Product.objects.filter(pk=line.product_id).update(stock=F("stock") + line.quantity)
                notify(
                    order.user,
                    f"Your refund of ₱{ret.refund_amount:,.2f} for order {order.number} was sent.",
                    order_url,
                )
                messages.success(request, "Marked as refunded. The buyer was notified.")
            else:
                messages.error(request, "This request cannot be changed that way.")
            return back

        if order.status == Order.Status.CANCELLED:
            messages.error(request, "A cancelled order cannot be changed.")
            return back

        if action == "confirm_payment":
            if order.payment_status in (Pay.COD, Pay.PAID):
                messages.error(request, "There is no payment to confirm on this order.")
            else:
                order.payment_status = Pay.PAID
                order.paid_at = timezone.now()
                order.payment_note = ""
                if order.status == Order.Status.PENDING:
                    order.status = Order.Status.PROCESSING
                order.save(update_fields=["payment_status", "paid_at", "payment_note", "status"])
                notify(order.user, f"Payment confirmed for order {order.number}. We are preparing it.", order_url)
                messages.success(request, f"Payment confirmed. {order.number} is now processing.")
            return back

        if action == "reject_payment":
            if order.payment_status != Pay.SUBMITTED:
                messages.error(request, "There is no submitted payment to reject.")
            else:
                order.payment_status = Pay.REJECTED
                order.payment_note = request.POST.get("note", "").strip()[:300]
                order.save(update_fields=["payment_status", "payment_note"])
                reason = f" Reason: {order.payment_note}." if order.payment_note else ""
                notify(
                    order.user,
                    f"Your payment for order {order.number} was rejected.{reason} Please send a new receipt.",
                    reverse("order_payment", args=[order.pk]),
                )
                messages.success(request, "Payment rejected. The buyer can send a new receipt.")
            return back

        new_status = request.POST.get("status", "")
        if new_status not in dict(Order.Status.choices) or new_status == order.status:
            return back
        unpaid = order.payment_status in (Pay.UNPAID, Pay.SUBMITTED, Pay.REJECTED)
        if unpaid and new_status in (Order.Status.PROCESSING, Order.Status.COMPLETED):
            messages.error(request, "Confirm the payment first, then process this order.")
            return back
        if new_status == Order.Status.CANCELLED:
            refund_due = cancel_order(order)  # puts the items back in stock
            if refund_due:
                messages.success(request, "Order cancelled. A refund is due to the buyer.")
        else:
            order.status = new_status
            fields = ["status"]
            if new_status == Order.Status.COMPLETED:
                order.completed_at = timezone.now()
                fields.append("completed_at")
            order.save(update_fields=fields)
        notify(order.user, f"Order {order.number} is now {order.get_status_display().lower()}.", order_url)
        messages.success(request, f"{order.number} is now {order.get_status_display().lower()}.")
        return back

    if not order.is_seen:
        order.is_seen = True
        order.save(update_fields=["is_seen"])
    return render(
        request,
        "private/order_detail.html",
        {"order": order, "statuses": Order.Status.choices},
    )


@staff_required
def messages_list(request):
    return render(request, "private/messages.html", {"contact_messages": ContactMessage.objects.all()})


@staff_required
@require_POST
def message_toggle(request, pk):
    message = get_object_or_404(ContactMessage, pk=pk)
    message.is_read = not message.is_read
    message.save(update_fields=["is_read"])
    return redirect("manage_messages")


def _valid_image(upload):
    return upload.content_type.startswith("image/") and upload.size <= 5 * 1024 * 1024


@staff_required
def content_index(request):
    return redirect("manage_content", page="home")


@staff_required
def content_edit(request, page):
    if page not in PAGES:
        raise Http404
    page_fields = [f for f in fields() if f["page"] == page]
    stored = {c.key: c for c in PageContent.objects.filter(key__in=[f["key"] for f in page_fields])}

    if request.method == "POST":
        problems = []
        for f in page_fields:
            row = stored.get(f["key"]) or PageContent(key=f["key"])
            if f["kind"] == "image":
                upload = request.FILES.get(f["key"])
                if upload:
                    if not _valid_image(upload):
                        problems.append(f'{f["label"]}: use an image file under 5 MB.')
                        continue
                    row.image = upload
                elif request.POST.get("reset_" + f["key"]) and row.image:
                    row.image.delete(save=False)
                    row.image = ""
            else:
                row.text = request.POST.get(f["key"], "").strip()
            row.save()
        for problem in problems:
            messages.error(request, problem)
        if not problems:
            messages.success(request, f"{PAGES[page]} content saved.")
        return redirect("manage_content", page=page)

    items = []
    for f in page_fields:
        item = dict(f)
        if f["kind"] == "image":
            item["image_url"] = get_image_url(request, f["key"])
            item["has_custom"] = bool(stored.get(f["key"]) and stored[f["key"]].image)
        else:
            item["value"] = get_text(request, f["key"])
        items.append(item)

    return render(
        request,
        "private/content.html",
        {"page": page, "pages": PAGES, "items": items, "view_url_name": PAGE_URL_NAMES[page]},
    )