from django.db import models,transaction
import re
from django.utils import timezone
from django.core.exceptions import ValidationError
from decimal import Decimal
from django.utils import timezone
from helperapp.models import BaseModel

class Restaurant(BaseModel):
    """
    Restaurant model — represents a restaurant or a branch.
    """
    name = models.CharField(max_length=200, unique=True)
    address = models.TextField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True, null=True)
    website = models.URLField(blank=True, null=True)
    description = models.TextField(blank=True)
    invoice_logo = models.ImageField(upload_to='invoice_logos/', blank=True, null=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Location(BaseModel):
    """
    Physical areas like 'AC Hall', 'Banquet Hall', 'Terrace', etc.
    """
    TYPE_CHOICES = [
        ('ac', 'AC Hall'),
        ('banquet', 'Banquet Hall'),
        ('terrace', 'Terrace'),
        ('outdoor', 'Outdoor'),
        ('bar', 'Bar'),
        ('other', 'Other'),
    ]

    name = models.CharField(max_length=120, unique=True)
    location_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='other')
    description = models.TextField(blank=True)
    capacity = models.PositiveIntegerField(null=True, blank=True, help_text="Max persons for this location")

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Table(BaseModel):
    """
    Table model — mapped to a Location.
    """
    location = models.ForeignKey(Location, related_name='tables', on_delete=models.CASCADE)
    qr_code = models.ImageField(upload_to="table_qr/", blank=True, null=True)
    name = models.CharField(max_length=50)  # e.g., "T1", "Corner-5"
    seats = models.PositiveSmallIntegerField(default=4)
    is_bookable = models.BooleanField(default=True)
    kot_sequence = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('location', 'name')
        indexes = [models.Index(fields=['location',])]

    def __str__(self):
        return f"{self.location.name} - {self.name}"
    
    


class Customer(BaseModel):
    """
    Customer (guest) management — supports walk-ins and pre-registered.
    """
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=20, blank=True, db_index=True)
    email = models.EmailField(blank=True, null=True)
    loyalty_points = models.IntegerField(default=0)

    class Meta:
        indexes = [models.Index(fields=['phone']), models.Index(fields=['email'])]

    def __str__(self):
        return f"{self.name} ({self.phone})" if self.phone else self.name


class MenuCategory(BaseModel):
    """
    Menu categories like 'Chinese', 'Punjabi', 'South-Indian', etc.
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Menu Categories"
        ordering = ['name']

    def __str__(self):
        return self.name


class MenuItem(BaseModel):
    """
    Menu items — linked to a category.
    """
    category = models.ForeignKey(
        MenuCategory,
        null=True,
        blank=True,
        related_name='menu_items',
        on_delete=models.SET_NULL
    )
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, blank=True, db_index=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ['name']
        indexes = [models.Index(fields=['name']), models.Index(fields=['code'])]

    def __str__(self):
        return self.name


class KOT(BaseModel):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('cooking', 'Cooking'),
        ('cooked', 'Cooked'),
        ('cancelled', 'Cancelled'),
        ('served', 'Served'),
        ('billed', 'Billed'),
    ]

    kot_number = models.CharField(max_length=50,blank=True)
    table = models.ForeignKey('Table', null=True, blank=True, related_name='kots', on_delete=models.SET_NULL)
    location = models.ForeignKey('Location', null=True, blank=True, related_name='kots', on_delete=models.SET_NULL)
    customer = models.ForeignKey('Customer', null=True, blank=True, related_name='kots', on_delete=models.SET_NULL)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True)


class KOTLine(BaseModel):
    """
    Individual items inside a KOT.
    """
    kot = models.ForeignKey(KOT, related_name='lines', on_delete=models.CASCADE)
    menu_item = models.ForeignKey(MenuItem, null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=200)
    qty = models.PositiveIntegerField(default=1)
    rate = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=KOT.STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True)

    def line_total(self):
        return self.qty * self.rate

    def __str__(self):
        return f"{self.name} x{self.qty}"


class BillBook(BaseModel):
    """
    Bill book — for invoice numbering series.
    """
    location = models.ForeignKey(Location, on_delete=models.CASCADE, related_name="bill_books")
    bill_book_number = models.CharField(max_length=120)

    class Meta:
        unique_together = ("location", "bill_book_number")

    def __str__(self):
        return self.bill_book_number




# Extract number from "INV-023" → 23
def extract_number(invoice_number: str) -> int:
    match = re.search(r'(\d+)$', invoice_number)
    if match:
        return int(match.group(1))
    return 0


def reorder_invoice_series():
    invoices = Invoice.objects.order_by("id")  # ensure true creation order

    # Find the highest locked number
    last_locked = Invoice.objects.filter(is_locked=True).order_by("id").last()
    lock_no = extract_number(last_locked.invoice_number) if last_locked else 0

    new_number = lock_no  # start AFTER the locked one

    for inv in invoices:
        old_no = extract_number(inv.invoice_number)

        # Only reorder invoices AFTER locked number
        if old_no > lock_no:
            new_number += 1
            new_code = f"INV-{new_number:03d}"

            # skip if already same
            if inv.invoice_number != new_code:
                inv.invoice_number = new_code
                inv.save(update_fields=["invoice_number"])



class Invoice(BaseModel):
    PAYMENT_TYPE_CHOICES = [
        ('cash', 'Cash'),
        ('card', 'Card'),
        ('online', 'Online'),
        ('other', 'Other'),
    ]

    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('partial', 'Partial'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled'),
    ]

    DISCOUNT_TYPE_CHOICES = [
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed Amount'),
    ]

    PREFIX = f"INV-{timezone.now().year}"

    invoice_number = models.CharField(max_length=80, unique=True)
    bill_book = models.ForeignKey(BillBook, null=True, blank=True, on_delete=models.SET_NULL)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    kot_refs = models.ManyToManyField(KOT, blank=True, related_name='invoices')
    issue_date = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')

    sub_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_type = models.CharField(max_length=20, choices=DISCOUNT_TYPE_CHOICES, default='fixed')
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPE_CHOICES, default='cash')
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    is_locked = models.BooleanField(default=False)

    class Meta:
        ordering = ['-issue_date']
        indexes = [
            models.Index(fields=['invoice_number']),
            models.Index(fields=['issue_date']),
        ]

    def __str__(self):
        return self.invoice_number

    # -----------------------------
    # AUTO GENERATE INVOICE NUMBER
    # -----------------------------
    def generate_invoice_number(self):
        total_invoices = Invoice.objects.count()
        next_no = total_invoices + 1
        return f"{self.PREFIX}-{next_no:03d}"

    # -----------------------------
    # SAVE WITH AUTO NUMBER + TOTALS
    # -----------------------------
    def save(self, *args, **kwargs):
        if not self.invoice_number:
            self.invoice_number = self.generate_invoice_number()
        super().save(*args, **kwargs)
        # Recalculate totals including tax and discount
        self.calculate_totals()
        super().save(update_fields=["sub_total", "tax_total", "total"])

    # -----------------------------
    # CALCULATE TOTALS + TAX + DISCOUNT
    # -----------------------------
    def calculate_totals(self):
        lines = self.lines.all()
        self.sub_total = sum((line.line_total for line in lines), Decimal(0))

        # -------------------------
        # TAX CALCULATION
        # -------------------------
        tax_total = Decimal(0)
        first_kot = self.kot_refs.first()
        location = first_kot.table.location if first_kot else None

        if location:
            taxes = location.taxes.filter(is_active=True)
            for tax in taxes:
                if tax.calculation_type == "percentage":
                    tax_amount = (self.sub_total * tax.tax_value) / Decimal(100)
                else:
                    tax_amount = tax.tax_value
                tax_total += tax_amount

        self.tax_total = tax_total

        # -------------------------
        # DISCOUNT CALCULATION
        # -------------------------
        discount_amount = Decimal(0)
        if self.discount_type == "percentage":
            discount_amount = (self.sub_total * self.discount) / Decimal(100)
        else:
            discount_amount = self.discount

        # -------------------------
        # FINAL TOTAL
        # -------------------------
        self.total = self.sub_total + self.tax_total - discount_amount

    # -----------------------------
    # DELETE WITH LOCK VALIDATION
    # -----------------------------
    def delete(self, *args, **kwargs):
        current_no = extract_number(self.invoice_number)
        last_locked = Invoice.objects.filter(is_locked=True).order_by("id").last()
        if last_locked:
            lock_no = extract_number(last_locked.invoice_number)
            if current_no <= lock_no:
                raise ValidationError("❌ Cannot delete! This invoice is before the locked invoice.")
        super().delete(*args, **kwargs)
        reorder_invoice_series()







class InvoiceLine(BaseModel):
    """
    Lines inside the invoice (snapshot of name/rate/qty).
    """
    invoice = models.ForeignKey(Invoice, related_name='lines', on_delete=models.CASCADE)
    menu_item = models.ForeignKey(MenuItem, null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=200)
    qty = models.PositiveIntegerField(default=1)
    rate = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    def save(self, *args, **kwargs):
        self.line_total = self.qty * self.rate
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} - {self.line_total}"

class LocationTax(BaseModel):
    """
    Defines tax rules for a specific location.
    Example:
        - CGST 2.5%
        - SGST 2.5%
        - Service Charge 5%
    """

    TAX_TYPE_CHOICES = [
        ('cgst', 'CGST'),
        ('sgst', 'SGST'),
        ('igst', 'IGST'),
        ('service_charge', 'Service Charge'),
        ('vat', 'VAT'),
        ('other', 'Other'),
    ]

    CALCULATION_TYPE_CHOICES = [
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed Amount'),
    ]

    location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name="taxes"
    )

    tax_name = models.CharField(max_length=100)
    tax_type = models.CharField(max_length=50, choices=TAX_TYPE_CHOICES)
    calculation_type = models.CharField(max_length=20, choices=CALCULATION_TYPE_CHOICES, default='percentage')

    tax_value = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        help_text="Percentage (e.g. 5) or Fixed amount (e.g. 100)"
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('location', 'tax_type')  # Prevent duplicate CGST/SGST entries for same location
        ordering = ['location__name', 'tax_type']

    def __str__(self):
        return f"{self.location.name} - {self.tax_name} ({self.tax_value}{'%' if self.calculation_type=='percentage' else ''})"
