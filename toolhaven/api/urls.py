from django.urls import path

from . import views

urlpatterns = [
    path("contact/", views.contact, name="api_contact"),
    path("products/", views.product_list, name="api_products"),
    path("cart/add/", views.cart_add, name="api_cart_add"),
    path("cart/update/", views.cart_update, name="api_cart_update"),
    path("cart/remove/", views.cart_remove, name="api_cart_remove"),
    path("checkout/", views.checkout, name="api_checkout"),
    path("notifications/", views.notifications, name="api_notifications"),
    path("notifications/read/", views.notifications_read, name="api_notifications_read"),
    path("admin/notifications/", views.admin_notifications, name="api_admin_notifications"),
    path("admin/stock/", views.admin_stock, name="api_admin_stock"),
]