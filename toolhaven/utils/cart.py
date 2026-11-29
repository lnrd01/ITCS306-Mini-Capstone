from decimal import Decimal

from core.models import Product

SESSION_KEY = "cart"


class Cart:
    """Session-based shopping cart: {product_id: quantity}."""

    def __init__(self, request):
        self.session = request.session
        self.data = self.session.get(SESSION_KEY, {})

    def _save(self):
        self.session[SESSION_KEY] = self.data
        self.session.modified = True

    def quantity(self, product):
        return self.data.get(str(product.pk), 0)

    def set(self, product, quantity):
        quantity = max(0, min(int(quantity), product.stock))
        if quantity == 0:
            self.data.pop(str(product.pk), None)
        else:
            self.data[str(product.pk)] = quantity
        self._save()

    def remove(self, product):
        self.set(product, 0)

    def count(self):
        return sum(self.data.values())

    def rows(self):
        """Return (rows, total) where each row has product, quantity, subtotal."""
        products = Product.objects.filter(pk__in=self.data.keys(), is_active=True)
        rows = []
        total = Decimal("0")
        for product in products:
            quantity = self.data[str(product.pk)]
            subtotal = product.price * quantity
            total += subtotal
            rows.append({"product": product, "quantity": quantity, "subtotal": subtotal})
        return rows, total

    def clear(self):
        self.data = {}
        self._save()
