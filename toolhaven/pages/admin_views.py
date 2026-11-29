"""Staff-only management pages: dashboard, products, orders, messages, page content."""
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import F, Max, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.models import ContactMessage, Order, PageContent, Product
from utils.content import PAGE_URL_NAMES, PAGES, fields, get_image_url, get_text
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
        items = items.filter(Q(name__icontains=q) | Q(description__icontains=q))
    return render(request, "private/products.html", {"products": items, "q": q})


@staff_required
def product_edit(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk else None
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        messages.success(request, f'Saved "{saved.name}".')
        return redirect("manage_products")
    return render(request, "private/product_form.html", {"form": form, "product": product})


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
    orders = Order.objects.prefetch_related("items")
    if status in dict(Order.Status.choices):
        orders = orders.filter(status=status)
    else:
        status = ""
    return render(
        request,
        "private/orders.html",
        {"orders": orders, "status": status, "statuses": Order.Status.choices},
    )


@staff_required
@require_POST
def orders_mark_seen(request):
    Order.objects.filter(is_seen=False).update(is_seen=True)
    messages.success(request, "All orders marked as seen.")
    return redirect("manage_orders")


@staff_required
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items"), pk=pk)

    if request.method == "POST":
        new_status = request.POST.get("status", "")
        if new_status not in dict(Order.Status.choices) or new_status == order.status:
            return redirect("manage_order", pk=order.pk)
        if order.status == Order.Status.CANCELLED:
            messages.error(request, "A cancelled order cannot be changed.")
            return redirect("manage_order", pk=order.pk)
        with transaction.atomic():
            if new_status == Order.Status.CANCELLED:
                # Put the items back on the shelf.
                for item in order.items.all():
                    if item.product_id:
                        Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
            order.status = new_status
            order.save(update_fields=["status"])
        messages.success(request, f"{order.number} is now {order.get_status_display().lower()}.")
        return redirect("manage_order", pk=order.pk)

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
