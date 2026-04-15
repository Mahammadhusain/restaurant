from django.contrib import admin
from django.utils.html import format_html
from .models import *
from helper.utils import BaseAdmin




# ===== Restaurant =====
@admin.register(Restaurant)
class RestaurantAdmin(BaseAdmin):
    list_display = ("name", "contact_phone", "email", "is_active", "created_at")
    search_fields = ("name", "contact_phone", "email")
    readonly_fields = ("created_at", "updated_at")


# ===== Location =====
@admin.register(Location)
class LocationAdmin(BaseAdmin):
    list_display = ('name', 'location_type', 'capacity', 'is_active', 'created_at', 'updated_at')
    list_filter = ('location_type', 'is_active')
    search_fields = ('name',)
    readonly_fields = ('created_at', 'updated_at')


# ===== Table =====
@admin.register(Table)
class TableAdmin(BaseAdmin):
    list_display = ('name', 'location', 'seats', 'is_bookable', 'is_active', 'created_at', 'updated_at')
    list_filter = ('location', 'is_bookable', 'is_active')
    search_fields = ('name', 'location__name')
    readonly_fields = ('created_at', 'updated_at')


# ===== Customer =====
@admin.register(Customer)
class CustomerAdmin(BaseAdmin):
    list_display = ('name', 'phone', 'email', 'loyalty_points', 'is_active', 'created_at', 'updated_at')
    search_fields = ('name', 'phone', 'email')
    list_filter = ('is_active',)
    readonly_fields = ('created_at', 'updated_at')


# ===== MenuCategory =====
@admin.register(MenuCategory)
class MenuCategoryAdmin(BaseAdmin):
    list_display = ('name', 'description', 'is_active', 'created_at', 'updated_at')
    search_fields = ('name',)
    list_filter = ('is_active',)
    readonly_fields = ('created_at', 'updated_at')


# ===== MenuItem =====
@admin.register(MenuItem)
class MenuItemAdmin(BaseAdmin):
    list_display = ('name', 'category', 'code', 'price', 'is_active', 'created_at', 'updated_at')
    search_fields = ('name', 'code')
    list_filter = ('category', 'is_active')
    readonly_fields = ('created_at', 'updated_at')


# ===== KOT (Kitchen Order Ticket) =====
from django.utils.html import format_html

@admin.register(KOT)
class KOTAdmin(BaseAdmin):
    list_display = (
        'id',
        'kot_number',
        'table', 
        'location', 
        'customer', 
        'status_icon',     # 👈 NEW ICON COLUMN
        # 'status',
        # 'is_active', 
        'created_at', 
        'updated_at'
    )

    list_filter = ('status', 'is_active')
    search_fields = ('kot_number', 'table__name', 'customer__name')
    readonly_fields = ('created_at', 'updated_at')


    def status_icon(self, obj):
        """Show colored icon based on status."""
        icons = {
            "pending": "🟡 Pending",
            "cooking": "🟠 Cooking",
            "cooked": "🔵 Cooked",
            "served": "🟢 Served",
            "cancelled": "⚫ Cancelled",
            "billed": "🔴 Billed",
        }

        status = obj.status or "unknown"

        label = icons.get(status, "❓ Unknown")

        return format_html(f"<span style='font-size:14px;'>{label}</span>")

    status_icon.short_description = "Status"



# ===== KOTLine =====
@admin.register(KOTLine)
class KOTLineAdmin(BaseAdmin):
    list_display = ('name', 'kot', 'menu_item', 'qty', 'rate', 'status', 'is_active', 'created_at', 'updated_at')
    list_filter = ('status', 'is_active')
    search_fields = ('name', 'menu_item__name')
    readonly_fields = ('created_at', 'updated_at')


# ===== BillBook =====
@admin.register(BillBook)
class BillBookAdmin(BaseAdmin):
    list_display = ('bill_book_number', 'is_active', 'created_at', 'updated_at')
    search_fields = ('bill_book_number',)
    list_filter = ('is_active',)
    readonly_fields = ('created_at', 'updated_at')


# ===== Invoice =====
class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 0
    readonly_fields = ('line_total',)

@admin.register(Invoice)
class InvoiceAdmin(BaseAdmin):
    list_display = (
        'invoice_number',
        'customer_name',
        'colored_status',
        'issue_date',
        'total',
        'paid_amount',
        'is_locked',
        'is_active',
    )

    list_filter = ('status', 'is_locked', 'is_active')
    search_fields = ('invoice_number', 'customer__name')
    readonly_fields = (
        'invoice_number',     # Avoid accidental edits
        'sub_total',
        'tax_total',
        'total',
        'issue_date',
        'created_at',
        'updated_at',
    )

    inlines = [InvoiceLineInline]

    actions = ['lock_selected', 'unlock_selected', 'reorder_series_action']

    # --------------------
    # DISPLAY HELPERS
    # --------------------
    def customer_name(self, obj):
        return obj.customer.name if obj.customer else "-"
    customer_name.short_description = "Customer"

    def colored_status(self, obj):
        color = {
            'draft': 'gray',
            'partial': 'orange',
            'paid': 'green',
            'cancelled': 'red',
        }.get(obj.status, 'black')

        return format_html(
            f'<span style="color:{color}; font-weight:bold;">{obj.status.upper()}</span>'
        )
    colored_status.short_description = "Status"

    # --------------------
    # ACTION: LOCK
    # --------------------
    def lock_selected(self, request, queryset):
        updated = queryset.update(is_locked=True)
        self.message_user(request, f"{updated} invoice(s) locked.")
    lock_selected.short_description = "🔐 Lock selected invoices"

    # --------------------
    # ACTION: UNLOCK
    # --------------------
    def unlock_selected(self, request, queryset):
        updated = queryset.update(is_locked=False)
        self.message_user(request, f"{updated} invoice(s) unlocked.")


    

@admin.register(LocationTax)
class LocationTaxAdmin(BaseAdmin):
    list_display = (
        "location",
        "tax_name",
        "tax_type",
        "calculation_type",
        "tax_value",
        "is_active",
    )

    list_filter = ("location", "tax_type", "calculation_type", "is_active")
    search_fields = ("tax_name", "location__name")
    autocomplete_fields = ("location",)