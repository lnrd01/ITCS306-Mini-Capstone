import logging
import smtplib

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView, PasswordResetView
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST

from core.models import Notification, Order, Product, Profile, ReturnRequest
from utils.cart import Cart, parse_ids
from utils.content import get_text
from utils.orders import cancel_order

from .forms import (
    AccountForm,
    PaymentProofForm,
    ReturnRequestForm,
    SignupForm,
    StyledAuthenticationForm,
    StyledPasswordChangeForm,
)


def home(request):
    return render(request, "public/index.html")


def about(request):
    return render(request, "public/about.html")


def contact(request):
    return render(request, "public/contact.html")


def products(request):
    base = Product.objects.filter(is_active=True)
    q = request.GET.get("q", "").strip()
    if q:
        base = base.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(category__icontains=q))

    counts = dict(base.order_by().values_list("category").annotate(n=Count("pk")))
    names = sorted((c for c in counts if c), key=str.lower)

    category = request.GET.get("category", "")
    items = base
    if category == "_none" and counts.get("", 0):
        items = base.filter(category="")
    elif category in names:
        items = base.filter(category=category)
    else:
        category = ""

    tabs = [("", "All", sum(counts.values()))]
    tabs += [(name, name, counts[name]) for name in names]
    if names and counts.get("", 0):
        tabs.append(("_none", "Other", counts[""]))

    return render(
        request,
        "public/products.html",
        {"products": items, "q": q, "category": category, "tabs": tabs},
    )


@login_required
def cart(request):
    rows, total = Cart(request).rows()
    return render(request, "public/cart.html", {"rows": rows, "total": total})


@login_required
def checkout(request):
    cart = Cart(request)
    raw = request.GET.get("items")
    only = parse_ids(raw) if raw is not None else None  # no ?items= means every item
    rows, total = cart.rows(only=only)
    if not rows:
        return redirect("cart")
    user = request.user
    profile = Profile.objects.filter(user=user).first()
    initial = {
        "name": user.get_full_name() or user.get_username(),
        "email": user.email,
        "phone": profile.phone if profile else "",
        "address": profile.address if profile else "",
    }
    return render(
        request,
        "public/checkout.html",
        {
            "rows": rows,
            "total": total,
            "initial": initial,
            "selected_ids": ",".join(str(r["product"].pk) for r in rows),
            "others": max(len(cart.data) - len(rows), 0),
        },
    )


def _customer_order(request, pk):
    """Fetch an order the current visitor is allowed to see, or raise 404."""
    order = get_object_or_404(Order.objects.prefetch_related("items", "return_requests__lines"), pk=pk)
    user = request.user
    allowed = request.session.get("last_order_id") == order.pk or (
        user.is_authenticated and (order.user_id == user.pk or user.is_staff)
    )
    if not allowed:
        raise Http404
    return order


@login_required
def order_success(request, pk):
    return render(
        request,
        "public/order_success.html",
        {"order": _customer_order(request, pk), "window_days": settings.RETURN_WINDOW_DAYS},
    )


@login_required
def order_payment(request, pk):
    """Step 2 of checkout for GCash and bank transfer: pay, then send the reference and receipt."""
    order = _customer_order(request, pk)
    Pay = Order.PaymentStatus
    if (
        not order.needs_online_payment
        or order.status == Order.Status.CANCELLED
        or order.payment_status in (Pay.SUBMITTED, Pay.PAID)
    ):
        return redirect("order_success", pk=order.pk)

    form = PaymentProofForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        order.payment_reference = form.cleaned_data["reference_number"]
        order.payment_proof = form.cleaned_data["proof"]
        order.payment_status = Pay.SUBMITTED
        order.is_seen = False  # alerts the admin
        order.save(update_fields=["payment_reference", "payment_proof", "payment_status", "is_seen"])
        return redirect("order_success", pk=order.pk)
    return render(request, "public/payment.html", {"order": order, "form": form})


@login_required
@require_POST
def order_cancel(request, pk):
    """Buyers can cancel until the order is completed."""
    order = _customer_order(request, pk)
    if order.can_cancel:
        cancel_order(order, request.POST.get("reason", ""), by_customer=True)
    return redirect("order_success", pk=order.pk)


@login_required
def order_return(request, pk):
    """Ask for a return and/or refund on a completed order."""
    order = _customer_order(request, pk)
    if not order.can_return:
        return redirect("order_success", pk=order.pk)

    form = ReturnRequestForm(request.POST or None, request.FILES or None, items=order.returnable_items())
    if request.method == "POST" and form.is_valid():
        lines = list(form.cleaned_data["lines"])
        ret = ReturnRequest.objects.create(
            order=order,
            kind=form.cleaned_data["kind"],
            reason=form.cleaned_data["reason"],
            details=form.cleaned_data["details"].strip(),
            photo=form.cleaned_data.get("photo") or "",
            refund_amount=sum(line.subtotal for line in lines),
        )
        ret.lines.set(lines)
        order.is_seen = False  # alerts the admin
        order.save(update_fields=["is_seen"])
        return redirect("order_success", pk=order.pk)
    return render(
        request,
        "public/return_request.html",
        {"order": order, "form": form, "window_days": settings.RETURN_WINDOW_DAYS},
    )


@login_required
def my_orders(request):
    mine = Order.objects.filter(user=request.user)
    counts = dict(mine.order_by().values_list("status").annotate(n=Count("pk")))

    status = request.GET.get("status", "")
    labels = dict(Order.Status.choices)
    if status not in labels:
        status = ""

    orders = mine.prefetch_related("items")
    if status:
        orders = orders.filter(status=status)

    tabs = [("", "All", sum(counts.values()))]
    tabs += [(value, label, counts.get(value, 0)) for value, label in Order.Status.choices]
    return render(
        request,
        "public/my_orders.html",
        {"orders": orders, "status": status, "status_label": labels.get(status, ""), "tabs": tabs},
    )


@login_required
def account(request):
    """Account information page: see and edit name, email, phone and address."""
    user = request.user
    profile, _ = Profile.objects.get_or_create(user=user)
    form = AccountForm(request.POST or None, user=user, profile=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your account information was saved.")
        return redirect("account")

    orders = Order.objects.filter(user=user)
    stats = {
        "total": orders.count(),
        "active": orders.filter(status__in=[Order.Status.PENDING, Order.Status.PROCESSING]).count(),
        "completed": orders.filter(status=Order.Status.COMPLETED).count(),
    }
    return render(request, "account/account.html", {"form": form, "stats": stats})


logger = logging.getLogger(__name__)


class ToolPasswordResetView(PasswordResetView):
    """Same as Django's view, but a failed email shows a message instead of a crash page."""

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except (smtplib.SMTPException, OSError):
            logger.exception("Could not send the password reset email")
            form.add_error(
                None,
                "We could not send the email right now. Please try again later, "
                "or ask the shop owner to check the email settings.",
            )
            return self.form_invalid(form)


class ToolPasswordChangeView(SuccessMessageMixin, PasswordChangeView):
    template_name = "account/password.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("account")
    success_message = "Your password was changed."


@login_required
def account_notifications(request):
    """All updates for the user. The button marks them as read."""
    mine = Notification.objects.filter(user=request.user)
    if request.method == "POST":
        mine.filter(is_read=False).update(is_read=True)
        return redirect("account_notifications")
    return render(
        request,
        "account/notifications.html",
        {"items": mine[:50], "unread": mine.filter(is_read=False).count()},
    )


class ToolLoginView(LoginView):
    template_name = "auth/login.html"
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Django's LoginView sets site_name to the web address; use the shop name instead.
        context["site_name"] = get_text(self.request, "site.name")
        return context

    def get_default_redirect_url(self):
        # Admins land on the dashboard, customers on the home page.
        if self.request.user.is_staff:
            return reverse("manage_dashboard")
        return super().get_default_redirect_url()


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "auth/signup.html", {"form": form})