from django.core.management.base import BaseCommand

from core.models import Product

SAMPLE = [
    ("Claw Hammer 16oz", "Forged steel head with a shock-absorbing grip.", "349.00", 40),
    ("Adjustable Wrench 10in", "Chrome vanadium, smooth jaw adjustment.", "289.00", 35),
    ("Combination Pliers", "Cuts, grips and bends. Insulated handles.", "219.00", 50),
    ("Screwdriver Set (12 pcs)", "Phillips and flat heads in a carry case.", "399.00", 25),
    ("Ratchet Socket Set (40 pcs)", "Metric sockets with a quick-release ratchet.", "1299.00", 15),
    ("Locking Pliers 10in", "Strong clamping force for stubborn jobs.", "259.00", 30),
    ("Tape Measure 5m", "Wide blade, easy to read, auto-lock.", "149.00", 60),
    ("Cordless Drill 12V", "Two batteries, charger and 20 drill bits.", "2499.00", 10),
]


class Command(BaseCommand):
    help = "Add sample hardware products (skips ones that already exist)."

    def handle(self, *args, **options):
        created = 0
        for name, description, price, stock in SAMPLE:
            _, was_created = Product.objects.get_or_create(
                name=name,
                defaults={"description": description, "price": price, "stock": stock},
            )
            created += was_created
        self.stdout.write(self.style.SUCCESS(f"Added {created} product(s)."))
