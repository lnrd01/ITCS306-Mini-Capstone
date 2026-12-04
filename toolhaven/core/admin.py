from django.contrib import admin

from .models import ContactMessage, Notification, Order, OrderItem, PageContent, Product, Profile, ReturnRequest


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "stock", "is_active")
    list_editable = ("price", "stock", "is_active")
    search_fields = ("name", "description", "category")
    list_filter = ("category", "is_active")


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "phone", "created_at", "is_read")
    list_filter = ("is_read",)
    list_editable = ("is_read",)
    search_fields = ("name", "email", "message")
    readonly_fields = ("name", "email", "phone", "message", "created_at")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product", "product_name", "unit_price", "quantity")
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer_name", "total", "status", "payment_method", "payment_status", "created_at")
    list_filter = ("status", "payment_method", "payment_status", "is_seen")
    search_fields = ("customer_name", "email", "phone")
    inlines = [OrderItemInline]


admin.site.register(PageContent)
admin.site.register(Notification)
admin.site.register(ReturnRequest)
admin.site.register(Profile)