from django.core.management.base import BaseCommand

from core.models import Product

# (name, category, description, price, stock)
SAMPLE = [
    ("Claw Hammer 16oz", "Hand Tools", "Forged steel head with a shock-absorbing grip.", "349.00", 40),
    ("Adjustable Wrench 10in", "Hand Tools", "Chrome vanadium, smooth jaw adjustment.", "289.00", 35),
    ("Combination Pliers", "Hand Tools", "Cuts, grips and bends. Insulated handles.", "219.00", 50),
    ("Screwdriver Set (12 pcs)", "Tool Sets", "Phillips and flat heads in a carry case.", "399.00", 25),
    ("Ratchet Socket Set (40 pcs)", "Tool Sets", "Metric sockets with a quick-release ratchet.", "1299.00", 15),
    ("Locking Pliers 10in", "Hand Tools", "Strong clamping force for stubborn jobs.", "259.00", 30),
    ("Tape Measure 5m", "Measuring", "Wide blade, easy to read, auto-lock.", "149.00", 60),
    ("Cordless Drill 12V", "Power Tools", "Two batteries, charger and 20 drill bits.", "2499.00", 10),
]


class Command(BaseCommand):
    help = "Add sample hardware products. Existing ones are kept; a missing category is filled in."

    def handle(self, *args, **options):
        created = 0
        for name, category, description, price, stock in SAMPLE:
            product, was_created = Product.objects.get_or_create(
                name=name,
                defaults={"category": category, "description": description, "price": price, "stock": stock},
            )
            created += was_created
            if not was_created and not product.category:
                product.category = category
                product.save(update_fields=["category"])
        self.stdout.write(self.style.SUCCESS(f"Added {created} product(s)."))