from django.core.management.base import BaseCommand
from myapp.models import (
    Location, Table, Customer,
    MenuCategory, MenuItem,
    KOT, KOTLine,
    BillBook, Invoice, InvoiceLine
)
from django.contrib.auth import get_user_model
from django.utils import timezone
import random

class Command(BaseCommand):
    help = "Seed database with initial Indian restaurant data"

    def handle(self, *args, **options):
        self.stdout.write("Seeding data...")
        self.create_locations()
        self.create_tables()
        self.create_customers()
        self.create_menu_categories()
        self.create_menu_items()
        self.create_bill_books()
        # self.create_invoices()
        self.create_admin_user()
        self.stdout.write(self.style.SUCCESS("Data seeded successfully!"))

    # -------------------- Admin User --------------------
    def create_admin_user(self):
        User = get_user_model()
        admin_email = "admin@email.com"
        admin_password = "1"
        if not User.objects.filter(email=admin_email).exists():
            User.objects.create_superuser(email=admin_email, password=admin_password)
            self.stdout.write(self.style.SUCCESS(f"Admin user created: {admin_email}"))
        else:
            self.stdout.write(self.style.WARNING(f"Admin user already exists: {admin_email}"))

    # -------------------- Locations --------------------
    def create_locations(self):
        locations = [
            ("AC Hall", "ac", 100),
            ("Banquet Hall", "banquet", 250),
            ("Terrace", "terrace", 50),
            ("Outdoor", "outdoor", 150),
            ("Bar", "bar", 60),
        ]
        for name, ltype, capacity in locations:
            Location.objects.get_or_create(
                name=name,
                defaults={
                    "location_type": ltype,
                    "capacity": capacity,
                    "description": f"{name} for events"
                }
            )

    # -------------------- Tables --------------------
    def create_tables(self):
        for loc in Location.objects.all():
            for i in range(1, min(loc.capacity // 4, 10) + 1):  # 4 seats per table
                Table.objects.get_or_create(
                    location=loc,
                    name=f"T{i}",
                    defaults={
                        "seats": 4,
                        "is_bookable": True
                    }
                )

    # -------------------- Customers --------------------
    def create_customers(self):
        customers = [
            ("Rahul Sharma", "9876543210", "rahul.sharma@gmail.com"),
            ("Priya Singh", "9123456789", "priya.singh@gmail.com"),
            ("Amit Patel", "9988776655", ""),
            ("Sneha Reddy", "9001122334", "sneha.reddy@yahoo.com"),
        ]
        for name, phone, email in customers:
            Customer.objects.get_or_create(
                phone=phone,
                defaults={
                    "name": name,
                    "email": email,
                    "loyalty_points": random.randint(0, 200)
                }
            )

    # -------------------- Menu Categories --------------------
    def create_menu_categories(self):
        categories = ["Chinese", "Punjabi", "South Indian", "North Indian", "Italian", "Beverages"]
        for cat in categories:
            MenuCategory.objects.get_or_create(
                name=cat,
                defaults={"description": f"{cat} cuisine items"}
            )

    # -------------------- Menu Items --------------------
    def create_menu_items(self):
        items = [
            ("Chinese", "Veg Noodles", 120),
            ("Chinese", "Manchurian", 150),
            ("Punjabi", "Butter Chicken", 250),
            ("Punjabi", "Paneer Tikka", 180),
            ("South Indian", "Dosa", 100),
            ("South Indian", "Idli Sambhar", 90),
            ("Italian", "Pasta", 200),
            ("Beverages", "Masala Chai", 30),
        ]
        for cat_name, item_name, price in items:
            cat = MenuCategory.objects.get(name=cat_name)
            MenuItem.objects.get_or_create(
                name=item_name,
                category=cat,
                defaults={"price": price, "code": item_name[:3].upper()}
            )

    # -------------------- Bill Books --------------------
    def create_bill_books(self):

        for location in Location.objects.all():
            prefix = location.name[:3].upper()
            bill_number = f"{prefix}-001"

            BillBook.objects.get_or_create(
                location=location,
                bill_book_number=bill_number,
                defaults={"is_active": False}
            )


    # -------------------- Invoices --------------------
    # def create_invoices(self):
    #     bill_book = BillBook.objects.first()
    #     for i, cust in enumerate(Customer.objects.all(), start=1):
    #         invoice_number = bill_book.get_next_invoice_number()
    #         invoice, _ = Invoice.objects.get_or_create(
    #             invoice_number=invoice_number,
    #             defaults={
    #                 "bill_book": bill_book,
    #                 "customer": cust,
    #                 "issue_date": timezone.now(),
    #                 "status": "draft",
    #                 "sub_total": 0,
    #                 "tax_total": 0,
    #                 "discount": 0,
    #                 "total": 0,
    #                 "paid_amount": 0
    #             }
    #         )
    #         # Add random items
    #         menu_items = list(MenuItem.objects.all())
    #         for _ in range(random.randint(1, 3)):
    #             item = random.choice(menu_items)
    #             qty = random.randint(1, 3)
    #             line_total = item.price * qty
    #             InvoiceLine.objects.get_or_create(
    #                 invoice=invoice,
    #                 menu_item=item,
    #                 name=item.name,
    #                 defaults={
    #                     "qty": qty,
    #                     "rate": item.price,
    #                     "line_total": line_total
    #                 }
    #             )
