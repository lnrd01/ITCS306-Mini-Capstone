from django.db import transaction
from django.db.models import F

from core.models import Order, Product


def cancel_order(order, reason="", by_customer=False):
    """Cancel an order and put its items back in stock.

    If the buyer already sent an online payment, the order is marked "refund due".
    Returns True when a refund is due.
    """
    Pay = Order.PaymentStatus
    refund_due = order.needs_online_payment and order.payment_status in (Pay.SUBMITTED, Pay.PAID)
    fields = ["status", "cancel_reason"]

    with transaction.atomic():
        for item in order.items.all():
            if item.product_id:
                Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
        order.status = Order.Status.CANCELLED
        order.cancel_reason = reason.strip()[:200]
        if refund_due:
            order.payment_status = Pay.REFUND_DUE
            fields.append("payment_status")
        if by_customer:
            order.is_seen = False  # alerts the admin
            fields.append("is_seen")
        order.save(update_fields=fields)
    return refund_due