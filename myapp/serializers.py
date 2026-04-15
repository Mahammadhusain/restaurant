from rest_framework import serializers
from .models import *
from userapp.models import *
from django.db.models import Q
from django.db import transaction, IntegrityError
# =====================================================================
#  RestaurantSerializer 
# =====================================================================
# ------------------------------
# List / Retrieve Serializer
# ------------------------------
class RestaurantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Restaurant
        exclude = ["id", "created_at", "updated_at", "created_by", "updated_by", "is_active"]



# =====================================================================
#  LocationSerializer 
# =====================================================================
# ------------------------------
# List / Retrieve Serializer
# ------------------------------
class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = [
            "id",
            "name",
            "location_type",
            "description",
            "capacity",
            "created_at",
            "updated_at"
        ]


# ------------------------------
# Create / Update Serializer
# ------------------------------
class LocationCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["name", "location_type", "description", "capacity"]


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = '__all__'
# =====================================================================


# =====================================================================
#  TableSerializer 
# =====================================================================
# ------------------------------
# List / Retrieve Serializer
# ------------------------------
class TableSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = Table
        fields = [
            'id',
            'location', 'location_name',
            'name',
            'seats',
            'is_bookable',
            'created_at',
            'updated_at'
        ]


# ------------------------------
# Create / Update Serializer
# ------------------------------
class TableCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Table
        fields = ['location', 'name', 'seats', 'is_bookable']


# =================================================================
# CustomerSerializer
# =================================================================
class CustomerCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["name", "phone", "email", "loyalty_points"]

class CustomerListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name", "phone", "email", "loyalty_points", "created_at"]

class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = '__all__'
# =====================================================================


# =====================================================================
#  MenuCategorySerializer 
# =====================================================================
# ------------------------------
# Serializer for List/Retrieve
# ------------------------------
class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = ['id', 'name', 'description', 'created_at', 'updated_at']

# ------------------------------
# Serializer for Create/Update
# ------------------------------
class MenuCategoryCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = ['name', 'description']
# ------------------------------
# Category Serializer (Optional)
# ------------------------------
class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = '__all__'
# =====================================================================

# =====================================================================
#  MenuItemSerializer 
# =====================================================================
# ------------------------------
# Serializer for Listing/Detail
# ------------------------------
class MenuItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)

    class Meta:
        model = MenuItem
        fields = [
            'id', 'name', 'code', 'price',
            'category', 'category_name',
            'created_at', 'updated_at'
        ]

# ------------------------------
# Serializer for Create/Update
# ------------------------------
class MenuItemCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuItem
        fields = ['name', 'code', 'price', 'category']


# ------------------------------
# Category Serializer (Optional)
# ------------------------------
class CategoryWiseMenuItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuItem
        fields = [
            "id",
            "name",
            "code",
            "price",
        ]

# =====================================================================



class KOTLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = KOTLine
        fields = '__all__'

class KOTSerializer(serializers.ModelSerializer):
    lines = KOTLineSerializer(many=True, read_only=True)

    class Meta:
        model = KOT
        fields = '__all__'

    def create(self, validated_data):
        kot = KOT.objects.create(**validated_data)
        return kot

# =====================================================================
#  BillBookSerializer 
# =====================================================================
# ------------------------------
# List / Retrieve Serializer
# ------------------------------
class BillBookSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillBook
        fields = [
            "id",
            "bill_book_number",
            "created_at",
            "updated_at"
        ]


# ------------------------------
# Create / Update Serializer
# ------------------------------
class BillBookCreateUpdateSerializer(serializers.ModelSerializer):
    # bill_book_number = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = BillBook
        fields = ["location", "is_active"]

    # Create prefix from location name: "AC Hall" → "AC"
    def get_location_prefix(self, location):
        return location.name.strip()

    # Generate AC-001, AC-002 for each Location
    def generate_bill_number(self, location):
        prefix = self.get_location_prefix(location)

        bill_books = (
            BillBook.objects
            .select_for_update()
            .filter(location=location)
        )

        max_number = 0

        for obj in bill_books:
            try:
                clean = obj.bill_book_number.replace(" ", "")
                num = int(clean.split("-")[-1])
                max_number = max(max_number, num)
            except Exception:
                continue

        next_no = max_number + 1

        return f"{prefix}-{next_no:03d}"  # ✅ AC Hall-001

    # POST
    def create(self, validated_data):
        location = validated_data["location"]

        with transaction.atomic():  # ✅ REQUIRED
            number = self.generate_bill_number(location)
            print("Generated:", number)  # 👈 check this
            validated_data["bill_book_number"] = number

            BillBook.objects.filter(location=location).update(is_active=False)
            validated_data["is_active"] = True

            return super().create(validated_data)

    # PATCH allowed
    def update(self, instance, validated_data):
        return super().update(instance, validated_data)



class BillBookSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillBook
        fields = '__all__'
# =====================================================================


class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = '__all__'

class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = '__all__'

    # def create(self, validated_data):
    #     bill_book = validated_data.get('bill_book')
    #     if bill_book:
    #         validated_data['invoice_number'] = bill_book.get_next_invoice_number()
    #     invoice = Invoice.objects.create(**validated_data)
    #     return invoice


# restaurant/serializers.py
class KOTLineCreateSerializer(serializers.ModelSerializer):
    menu_item = serializers.CharField()  # 👈 accept string (code or name or id)
    name = serializers.CharField(required=False, allow_blank=True)
    rate = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)

    class Meta:
        model = KOTLine
        fields = ['menu_item', 'name', 'qty', 'rate', 'notes']

    def validate_menu_item(self, value):
        """
        Accepts menu_item as ID, code, or name
        """

        menu_obj = None

        # Try integer ID
        if str(value).isdigit():
            menu_obj = MenuItem.objects.filter(id=int(value)).first()
        else:
            # Try match by code or name (case-insensitive)
            menu_obj = MenuItem.objects.filter(
                Q(code__iexact=value) | Q(name__iexact=value)
            ).first()
            print(menu_obj,"=========================1")

        if not menu_obj:
            raise serializers.ValidationError(f"Menu item '{value}' not found.")

        # print("===========================",menu_obj)
        return menu_obj


class SingleOrderSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField(required=False)
    customer_name = serializers.CharField(required=False)
    customer_phone = serializers.CharField(required=False)
    table_id = serializers.IntegerField()
    location_id = serializers.IntegerField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    kot_lines = KOTLineCreateSerializer(many=True)
    bill_book_id = serializers.IntegerField()
    discount = serializers.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_amount = serializers.DecimalField(max_digits=12, decimal_places=2, default=0)

    def create(self, validated_data):
        kot_lines_data = validated_data.pop('kot_lines')
        customer_id = validated_data.pop('customer_id', None)
        customer_name = validated_data.pop('customer_name', None)
        customer_phone = validated_data.pop('customer_phone', None)
        bill_book_id = validated_data.pop('bill_book_id')
        discount = validated_data.pop('discount', 0)
        paid_amount = validated_data.pop('paid_amount', 0)

        with transaction.atomic():
            # ✅ Handle customer
            if customer_id:
                customer = Customer.objects.get(id=customer_id)
            else:
                customer, _ = Customer.objects.get_or_create(
                    phone=customer_phone or '',
                    defaults={'name': customer_name or ''}
                )

            # ✅ Create KOT
            kot = KOT.objects.create(
                customer=customer,
                table_id=validated_data['table_id'],
                location_id=validated_data.get('location_id'),
                notes=validated_data.get('notes', '')
            )

            # ✅ Process KOT lines
            kot_lines_instances = []
            for line in kot_lines_data:
                menu_obj = line.get('menu_item')  # already a MenuItem instance
                qty = line.get('qty', 1)
                rate = line.get('rate', menu_obj.price)

                kot_line = KOTLine.objects.create(
                    kot=kot,
                    menu_item=menu_obj,
                    name=menu_obj.name,
                    qty=qty,
                    rate=rate,
                    notes=line.get('notes', '')
                )
                kot_lines_instances.append(kot_line)

            # ✅ Create Invoice
            bill_book = BillBook.objects.get(id=bill_book_id)
            sub_total = sum([l.qty * l.rate for l in kot_lines_instances])
            total = sub_total - discount

            invoice = Invoice.objects.create(
                customer=customer,
                bill_book=bill_book,
                sub_total=sub_total,
                discount=discount,
                tax_total=0,
                total=total,
                paid_amount=paid_amount
            )

            # Link KOT to Invoice
            invoice.kot_refs.add(kot)

            # ✅ Create Invoice lines
            for l in kot_lines_instances:
                InvoiceLine.objects.create(
                    invoice=invoice,
                    menu_item=l.menu_item,
                    name=l.name,
                    qty=l.qty,
                    rate=l.rate,
                    line_total=l.qty * l.rate
                )

        return {
            'customer_id': customer.id,
            'customer_name': customer.name,
            'kot_number': kot.kot_number,
            'invoice_number': invoice.invoice_number,
            'sub_total': sub_total,
            'discount': discount,
            'total': total,
            'paid_amount': paid_amount
        }


class GetInvoiceLineSerializer(serializers.ModelSerializer):
    item_number = serializers.SerializerMethodField()

    class Meta:
        model = InvoiceLine
        fields = ["item_number", "id", "name", "qty", "rate", "line_total"]

    def get_item_number(self, obj):
        """
        Return 1-based index of this line inside the invoice
        """
        lines = list(obj.invoice.lines.all())
        return lines.index(obj) + 1



class GetInvoiceSerializer(serializers.ModelSerializer):
    lines = GetInvoiceLineSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "invoice_number", "issue_date", "status",
            "sub_total", "tax_total", "discount","discount_type", "total", "paid_amount",
            "notes", "customer", "kot_refs", "lines"
        ]



# ================================================================
#  All Dropdowns serializers
# ================================================================
class AllRolesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "name"]

class AllFeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feature
        fields = ["id", "name"]

class AllUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name"]


