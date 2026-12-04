from django.conf import settings
from django.contrib.auth.views import (
    LogoutView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
)
from django.urls import path, reverse_lazy

from . import admin_views, views
from .forms import StyledPasswordResetForm, StyledSetPasswordForm

urlpatterns = [
    # Public
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("products/", views.products, name="products"),
    path("cart/", views.cart, name="cart"),
    path("checkout/", views.checkout, name="checkout"),
    path("order/<int:pk>/", views.order_success, name="order_success"),
    path("order/<int:pk>/pay/", views.order_payment, name="order_payment"),
    path("order/<int:pk>/cancel/", views.order_cancel, name="order_cancel"),
    path("order/<int:pk>/return/", views.order_return, name="order_return"),
    path("my-orders/", views.my_orders, name="my_orders"),
    path("account/", views.account, name="account"),
    path("account/password/", views.ToolPasswordChangeView.as_view(), name="account_password"),
    path("account/notifications/", views.account_notifications, name="account_notifications"),
    path("login/", views.ToolLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("signup/", views.signup, name="signup"),
    # Forgot password: email a reset link, then let the user choose a new password
    path(
        "forgot-password/",
        views.ToolPasswordResetView.as_view(
            template_name="auth/password_reset.html",
            form_class=StyledPasswordResetForm,
            email_template_name="auth/password_reset_email.txt",
            subject_template_name="auth/password_reset_subject.txt",
            extra_email_context={"shop_name": settings.SITE_NAME},
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "forgot-password/sent/",
        PasswordResetDoneView.as_view(template_name="auth/password_reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        PasswordResetConfirmView.as_view(
            template_name="auth/password_reset_confirm.html",
            form_class=StyledSetPasswordForm,
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        PasswordResetCompleteView.as_view(template_name="auth/password_reset_complete.html"),
        name="password_reset_complete",
    ),
    # Staff only
    path("manage/", admin_views.dashboard, name="manage_dashboard"),
    path("manage/products/", admin_views.products_list, name="manage_products"),
    path("manage/products/new/", admin_views.product_edit, name="manage_product_new"),
    path("manage/products/<int:pk>/edit/", admin_views.product_edit, name="manage_product_edit"),
    path("manage/products/<int:pk>/delete/", admin_views.product_delete, name="manage_product_delete"),
    path("manage/orders/", admin_views.orders_list, name="manage_orders"),
    path("manage/orders/seen/", admin_views.orders_mark_seen, name="manage_orders_seen"),
    path("manage/orders/<int:pk>/", admin_views.order_detail, name="manage_order"),
    path("manage/messages/", admin_views.messages_list, name="manage_messages"),
    path("manage/messages/<int:pk>/toggle/", admin_views.message_toggle, name="manage_message_toggle"),
    path("manage/content/", admin_views.content_index, name="manage_content_index"),
    path("manage/content/<str:page>/", admin_views.content_edit, name="manage_content"),
]