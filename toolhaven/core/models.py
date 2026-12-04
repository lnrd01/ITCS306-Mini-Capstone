from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Product(models.Model):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    category = models.CharField(
        max_length=60, blank=True, help_text="Label that groups products on the shop page, e.g. Hand Tools"
    )
    image = models.ImageField(upload_to="products/", blank=True)
    image_url = models.URLField(blank=True, help_text="Optional link, used only when no image is uploaded")
    is_active = models.BooleanField(default=True, help_text="Untick to hide from the shop")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def photo_url(self):
        if self.image:
            return self.image.url
        return self.image_url

    @property
    def is_low_stock(self):
        return self.stock <= settings.LOW_STOCK_THRESHOLD


class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.created_at:%Y-%m-%d})"


class PageContent(models.Model):
    """Text or image an admin has changed. Missing rows fall back to defaults in utils/content.py."""

    key = models.CharField(max_length=100, unique=True)
    text = models.TextField(blank=True)
    image = models.ImageField(upload_to="site/", blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.key


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class DeliveryMethod(models.TextChoices):
        DELIVERY = "DELIVERY", "Delivery"
        PICKUP = "PICKUP", "Pick up"

    class PaymentMethod(models.TextChoices):
        COD = "COD", "Cash on Delivery"
        GCASH = "GCASH", "GCash"
        BANK = "BANK", "Bank Transfer"

    class PaymentStatus(models.TextChoices):
        COD = "cod", "Pay on delivery"
        UNPAID = "unpaid", "Awaiting payment"
        SUBMITTED = "submitted", "Payment submitted"
        PAID = "paid", "Paid"
        REJECTED = "rejected", "Payment rejected"
        REFUND_DUE = "refund_due", "Refund due"
        REFUNDED = "refunded", "Refunded"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders"
    )
    customer_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    address = models.TextField()
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_seen = models.BooleanField(default=False, help_text="Set once an admin opens the order")
    delivery_method = models.CharField(max_length=8, choices=DeliveryMethod.choices, default=DeliveryMethod.DELIVERY)
    payment_method = models.CharField(max_length=5, choices=PaymentMethod.choices, default=PaymentMethod.COD)
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.COD)
    payment_reference = models.CharField(max_length=60, blank=True)
    payment_proof = models.ImageField(upload_to="payments/", blank=True)
    payment_note = models.TextField(blank=True, help_text="Reason shown to the buyer when a payment is rejected")
    paid_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order {self.number}"

    @property
    def number(self):
        return f"#{self.pk:04d}"

    @property
    def is_pickup(self):
        return self.delivery_method == self.DeliveryMethod.PICKUP

    @property
    def payment_method_text(self):
        """Same as the payment method name, but cash orders say "pickup" instead of "delivery" when picked up."""
        if self.payment_method == self.PaymentMethod.COD and self.is_pickup:
            return "Cash on Pickup"
        return self.get_payment_method_display()

    @property
    def payment_status_text(self):
        if self.payment_status == self.PaymentStatus.COD and self.is_pickup:
            return "Pay on pickup"
        return self.get_payment_status_display()

    @property
    def needs_online_payment(self):
        return self.payment_method != self.PaymentMethod.COD

    @property
    def can_pay(self):
        """True while the buyer still has to pay (or pay again after a rejection)."""
        return (
            self.needs_online_payment
            and self.status != self.Status.CANCELLED
            and self.payment_status in (self.PaymentStatus.UNPAID, self.PaymentStatus.REJECTED)
        )

    @property
    def can_cancel(self):
        """Buyers can cancel until the order is completed."""
        return self.status in (self.Status.PENDING, self.Status.PROCESSING)

    @property
    def return_window_open(self):
        if self.status != self.Status.COMPLETED:
            return False
        if not self.completed_at:
            return True
        return timezone.now() <= self.completed_at + timedelta(days=settings.RETURN_WINDOW_DAYS)

    def returnable_items(self):
        """Order lines that are not already part of a return or refund request."""
        taken = self.return_requests.exclude(status=ReturnRequest.Status.REJECTED).values_list("lines", flat=True)
        return self.items.exclude(pk__in=[pk for pk in taken if pk])

    @property
    def can_return(self):
        return self.return_window_open and self.returnable_items().exists()


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=120)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.quantity} x {self.product_name}"

    @property
    def subtotal(self):
        return self.unit_price * self.quantity


class Notification(models.Model):
    """An update shown in a user's notification bell (for example: payment confirmed)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=300)
    url = models.CharField(max_length=200, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} - {self.message[:40]}"


class ReturnRequest(models.Model):
    """A buyer's request to return items and/or get a refund after an order is completed."""

    class Kind(models.TextChoices):
        RETURN = "return", "Return and refund"
        REFUND = "refund", "Refund only"

    class Reason(models.TextChoices):
        DAMAGED = "damaged", "Item arrived damaged"
        WRONG = "wrong", "Wrong item received"
        DEFECTIVE = "defective", "Item does not work"
        NOT_AS_DESCRIBED = "not_as_described", "Not as described"
        MISSING = "missing", "Item or part is missing"
        OTHER = "other", "Other reason"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Waiting for review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        REFUNDED = "refunded", "Refunded"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="return_requests")
    lines = models.ManyToManyField(OrderItem, related_name="return_requests")
    kind = models.CharField(max_length=6, choices=Kind.choices, default=Kind.RETURN)
    reason = models.CharField(max_length=16, choices=Reason.choices)
    details = models.TextField(blank=True)
    photo = models.ImageField(upload_to="returns/", blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED)
    admin_note = models.TextField(blank=True, help_text="Shown to the buyer")
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} for {self.order.number}"


class Profile(models.Model):
    """Extra account information: a saved phone number and address for faster checkout."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)

    def __str__(self):
        return f"Profile of {self.user}"