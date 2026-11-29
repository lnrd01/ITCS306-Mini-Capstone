from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.models import Order, Product
from utils.cart import Cart

from .forms import SignupForm, StyledAuthenticationForm


def home(request):
    return render(request, "public/index.html")


def about(request):
    return render(request, "public/about.html")


def contact(request):
    return render(request, "public/contact.html")


def products(request):
    items = Product.objects.filter(is_active=True)
    q = request.GET.get("q", "").strip()
    if q:
        items = items.filter(Q(name__icontains=q) | Q(description__icontains=q))
    return render(request, "public/products.html", {"products": items, "q": q})


@login_required
def cart(request):
    rows, total = Cart(request).rows()
    return render(request, "public/cart.html", {"rows": rows, "total": total})


@login_required
def checkout(request):
    rows, total = Cart(request).rows()
    if not rows:
        return redirect("cart")
    user = request.user
    initial = {"name": "", "email": ""}
    if user.is_authenticated:
        initial = {"name": user.get_full_name() or user.get_username(), "email": user.email}
    return render(request, "public/checkout.html", {"rows": rows, "total": total, "initial": initial})


def order_success(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items"), pk=pk)
    user = request.user
    allowed = request.session.get("last_order_id") == order.pk or (
        user.is_authenticated and (order.user_id == user.pk or user.is_staff)
    )
    if not allowed:
        raise Http404
    return render(request, "public/order_success.html", {"order": order})


class ToolLoginView(LoginView):
    template_name = "auth/login.html"
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True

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