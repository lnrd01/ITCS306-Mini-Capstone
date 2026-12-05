from decimal import Decimal

from core.models import Product

SESSION_KEY = "cart"


def parse_ids(raw):
    """'3,5,x' -> [3, 5]. Anything that is not a whole number is ignored."""
    ids = []
    for part in str(raw or "").split(","):
        part = part.strip()
        if part.isdigit():
            ids.append(int(part))
    return ids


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

    def rows(self, only=None):
        """Return (rows, total) where each row has product, quantity, subtotal.

        Pass `only` (a list of product ids) to look at just those items in the cart.
        """
        keys = list(self.data.keys())
        if only is not None:
            wanted = {str(i) for i in only}
            keys = [k for k in keys if k in wanted]
        products = Product.objects.filter(pk__in=keys, is_active=True)
        rows = []
        total = Decimal("0")
        for product in products:
            quantity = self.data[str(product.pk)]
            subtotal = product.price * quantity
            total += subtotal
            rows.append({"product": product, "quantity": quantity, "subtotal": subtotal})
        return rows, total

    def remove_many(self, product_ids):
        for pid in product_ids:
            self.data.pop(str(pid), None)
        self._save()

    def clear(self):
        self.data = {}
        self._save()