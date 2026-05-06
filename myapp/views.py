from decimal import Decimal
from django.db.models import Q,Exists, OuterRef
from rest_framework import viewsets, status
from .models import MenuItem
from rest_framework.views import APIView
from collections import defaultdict
from rest_framework.response import Response
from rest_framework.filters import SearchFilter, OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend
from .serializers import *
from django.http import HttpResponse
from weasyprint import HTML
from django.db.models import Prefetch
from rest_framework.decorators import action
from .models import reorder_invoice_series, extract_number
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from datetime import datetime
from django.conf import settings
from helper.utils import *
from django.shortcuts import get_object_or_404
from .models import *
from .serializers import *
from .filters import *

# =================================================================
# RestaurantAPIView
# =================================================================
class RestaurantAPIView(BaseAPIView):
    feature_name = "restaurant_config"   # 🔐 REQUIRED

    def get_object(self):
        return Restaurant.objects.first()

    # -------------------------
    # GET
    # -------------------------
    def get(self, request):
        restaurant = self.get_object()
        if not restaurant:
            return Response(
                {"status": False, "message": "Restaurant not found"},
                status=404
            )

        serializer = RestaurantSerializer(restaurant, context={"request": request})
        return Response({
            "status": True,
            "message": "Restaurant details",
            "data": serializer.data
        })

    # -------------------------
    # POST (Create – only once)
    # -------------------------
    def post(self, request):
        if Restaurant.objects.exists():
            return Response(
                {
                    "status": False,
                    "message": "Restaurant already exists."
                },
                status=400
            )

        serializer = RestaurantSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({
            "status": True,
            "message": "Restaurant created successfully",
            "data": serializer.data
        }, status=201)

    # -------------------------
    # PUT
    # -------------------------
    def put(self, request):
        restaurant = self.get_object()
        if not restaurant:
            return Response(
                {
                    "status": False, 
                    "message": "Restaurant not found"},
                status=404
            )

        serializer = RestaurantSerializer(
            restaurant,
            data=request.data
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({
            "status": True,
            "message": "Restaurant updated successfully",
            "data": serializer.data
        })

    # -------------------------
    # PATCH
    # -------------------------
    def patch(self, request):
        restaurant = self.get_object()
        if not restaurant:
            return Response(
                {"status": False, "message": "Restaurant not found"},
                status=404
            )

        serializer = RestaurantSerializer(
            restaurant,
            data=request.data,
            partial=True,
            context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({
            "status": True,
            "message": "Restaurant updated successfully",
            "data": serializer.data
        })


# =================================================================
# LocationViewSet
# =================================================================
class LocationViewSet(BaseModelViewSet):
    queryset = Location.objects.all()
    serializer_class = LocationSerializer
    filterset_class = LocationFilter
    feature_name = "locations"

    # 🔍 Search + 🎯 Filter + ↕ Ordering
    filter_backends = [
        SearchFilter,
        DjangoFilterBackend,
        OrderingFilter,
    ]

    search_fields = [
        "name",
        "description",
    ]


    ordering_fields = [
        "name",
        "capacity",
        "created_at",
    ]

    ordering = ["name"]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return LocationCreateUpdateSerializer
        return LocationSerializer
# =================================================================

# =================================================================
# TableViewSet
# =================================================================
class TableViewSet(BaseModelViewSet):
    queryset = Table.objects.all()
    serializer_class = TableSerializer
    filterset_class = TableFilter
    feature_name = "tables"

    filter_backends = [
        SearchFilter,
        DjangoFilterBackend,
        OrderingFilter,
    ]

    search_fields = [
        "name",
    ]


    ordering_fields = [
        "name",
        "seats",
        "created_at",
    ]

    ordering = ["name"]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return TableCreateUpdateSerializer
        return TableSerializer
# =================================================================



# =================================================================
# CustomerViewSet
# =================================================================
class CustomerViewSet(BaseModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerListSerializer
    filterset_class = CustomerFilter
    feature_name = "customers"

    filter_backends = [
        SearchFilter,
        DjangoFilterBackend,
        OrderingFilter,
    ]

    search_fields = [
        "name",
        "phone",
        "email",
    ]


    ordering_fields = [
        "name",
        "loyalty_points",
        "created_at",
    ]

    ordering = ["-created_at"]

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return CustomerCreateUpdateSerializer
        return CustomerListSerializer
# =================================================================


# =================================================================
# MenuCategoryViewSet
# =================================================================
class MenuCategoryViewSet(BaseModelViewSet):
    queryset = MenuCategory.objects.all().order_by('-created_at')
    serializer_class = MenuCategorySerializer
    feature_name = "menu_categories"

    filter_backends = [
        SearchFilter,
        OrderingFilter,
    ]

    search_fields = [
        "name",
        "description",
    ]

    ordering_fields = [
        "name",
        "created_at",
    ]

    ordering = ["name"]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return MenuCategoryCreateUpdateSerializer
        return MenuCategorySerializer
# =================================================================



# =================================================================
# MenuItemViewSet
# =================================================================
class MenuItemViewSet(BaseModelViewSet):
    # public_actions = ["list", "retrieve"]
    # public = True
    feature_name = "menu_items"

    queryset = MenuItem.objects.all().select_related('category').order_by('-created_at')
    serializer_class = MenuItemSerializer
    filterset_class = MenuItemFilter

    filter_backends = [
        SearchFilter,
        DjangoFilterBackend,
        OrderingFilter,
    ]

    search_fields = [
        "name",
        "code",
    ]


    ordering_fields = [
        "name",
        "price",
        "created_at",
    ]

    ordering = ["name"]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return MenuItemCreateUpdateSerializer
        return MenuItemSerializer
# =================================================================

 
# CategoryWiseMenuItemAPIView
class MenuCategoryWiseItemsAPIView(BaseAPIView):

    public_methods = ["get"]

    def get(self, request):
        category_id = request.query_params.get("category_id")
        search = request.query_params.get("search")

        categories = MenuCategory.objects.prefetch_related("menu_items")

        # ✅ Filter by category_id
        if category_id:
            categories = categories.filter(id=category_id)

        response_data = []

        for category in categories:
            items = category.menu_items.all()

            # ✅ Apply search filter
            if search:
                items = items.filter(
                    Q(name__icontains=search) |
                    Q(code__icontains=search)
                )

            # Skip empty categories when searching
            if search and not items.exists():
                continue

            response_data.append({
                "category_id": category.id,
                "category_name": category.name,
                "items": CategoryWiseMenuItemSerializer(items, many=True).data
            })

        return Response(
            {
                "status": True,
                "message": "Menu items retrieved successfully",
                "data": response_data
            },
            status=status.HTTP_200_OK
        )



class KOTViewSet(viewsets.ModelViewSet):
    queryset = KOT.objects.all()
    serializer_class = KOTSerializer

class KOTLineViewSet(viewsets.ModelViewSet):
    queryset = KOTLine.objects.all()
    serializer_class = KOTLineSerializer


# =================================================================
# BillBookViewSet
# =================================================================
class BillBookViewSet(BaseModelViewSet):
    queryset = BillBook.objects.all()
    serializer_class = BillBookSerializer

    feature_name = "bill_books"

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return BillBookCreateUpdateSerializer
        return BillBookSerializer
# =================================================================


# ========================================================
# InvoiceViewSet
# ========================================================
class InvoiceViewSet(BaseModelViewSet):
    queryset = Invoice.objects.all().order_by("-issue_date")
    serializer_class = InvoiceSerializer
    feature_name = "invoices"

    # --------------------------------------------------
    # 🔒 TOGGLE LOCK / UNLOCK ENDPOINT
    # --------------------------------------------------
    @action(detail=True, methods=["post"])
    def toggle_lock(self, request, pk=None):
        invoice = self.get_object()

        invoice.is_locked = not invoice.is_locked
        invoice.save(update_fields=["is_locked"])

        state = "locked" if invoice.is_locked else "unlocked"

        return Response(
            {"status":True,"message": f"Invoice {invoice.invoice_number} is now {state}."},
            status=200
        )

    # --------------------------------------------------
    # ❌ DELETE INVOICE → AUTO REORDER
    # --------------------------------------------------
    def destroy(self, request, *args, **kwargs):
        invoice = self.get_object()

        current_no = extract_number(invoice.invoice_number)

        # check locked validation
        last_locked = Invoice.objects.filter(is_locked=True).order_by("id").last()

        if last_locked:
            locked_no = extract_number(last_locked.invoice_number)

            if current_no <= locked_no:
                return Response(
                    {"status":False,"message": "❌ Cannot delete! This invoice is before the locked invoice."},
                    status=400
                )

        # delete invoice
        response = super().destroy(request, *args, **kwargs)

        # reorder series AFTER delete
        reorder_invoice_series()

        return Response(

            {"status":True,"message": "Invoice deleted and series reordered successfully."},
            status=200
        )



class InvoiceLineViewSet(viewsets.ModelViewSet):
    queryset = InvoiceLine.objects.all()
    serializer_class = InvoiceLineSerializer



# =========================================================

# class GetBillingSessionAPIView(BaseAPIView):
#     feature_name = "get_billing_session"
#     public = True

#     def get(self, request, table_id):

#         # 🔍 Find table
#         try:
#             table = Table.objects.select_related("location").get(id=table_id)
#         except Table.DoesNotExist:
#             return Response(
#                 {"status": False, "message": "Invalid table ID"},
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         # 🔍 Fetch only ACTIVE KOTs (pending session)
#         kots = (
#             KOT.objects.filter(table_id=table_id)
#             .exclude(status__in=["served", "billed"])   # <-- FIXED HERE
#             .order_by("-created_at")
#         )

#         if not kots.exists():
#             return Response(
#                 {"status": False, "message": "No active billing session found"},
#                 status=status.HTTP_404_NOT_FOUND,
#             )

#         cart_total = 0
#         all_items = []
#         kots_data = []

#         for kot in kots:
#             lines = KOTLine.objects.filter(kot=kot)

#             kot_total = sum(float(line.qty * line.rate) for line in lines)
#             cart_total += kot_total

#             items_data = [
#                 {   "kot_id": kot.id,
#                     "item_id": line.menu_item_id,
#                     "name": line.name,
#                     "qty": line.qty,
#                     "price": float(line.rate),
#                     "item_total": float(line.qty * line.rate),
#                     "status": line.status,
#                     "notes": line.notes,
#                 }
#                 for line in lines
#             ]

#             all_items.extend(items_data)

#             kots_data.append({
#                 "id": kot.id,
#                 "kot_number": kot.kot_number,
#                 "status": kot.status,
#                 "kot_total": round(kot_total, 2),
#                 "items": items_data,
#                 "notes": kot.notes,
#             })

#         data = {
#             "table_id": table.id,
#             "table_name": table.name,
#             "location": table.location.name if table.location else None,
#             "customer_id": kots.first().customer_id,
#             "cart_total": round(cart_total, 2),
#             "kots": kots_data,
#             "flattened_items": all_items,
#         }

#         return Response(
#             {
#                 "status": True,
#                 "message": "Billing session fetched successfully",
#                 "data": data,
#             },
#             status=status.HTTP_200_OK,
#         )

class GetBillingSessionAPIView(BaseAPIView):
    feature_name = "get_billing_session"
    public = True

    def get(self, request, table_id):

        # -----------------------------------
        # 🔍 GET TABLE
        # -----------------------------------
        try:
            table = Table.objects.select_related("location").get(id=table_id)
        except Table.DoesNotExist:
            return Response(
                {"status": False, "message": "Invalid table ID"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # -----------------------------------
        # 🔍 FETCH ACTIVE KOTs
        # -----------------------------------
        kots = (
            KOT.objects.filter(table_id=table_id)
            .exclude(status__in=["served", "billed"])
            .order_by("-created_at")
        )

        if not kots.exists():
            return Response(
                {"status": False, "message": "No active billing session found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        cart_total = 0
        kots_data = []
        merged_items = {}  # ✅ for flattened_items

        # -----------------------------------
        # 🔁 PROCESS KOTs
        # -----------------------------------
        for kot in kots:
            lines = KOTLine.objects.filter(kot=kot)

            kot_total = 0
            items_data = []

            for line in lines:
                item_total = float(line.qty * line.rate)
                kot_total += item_total

                # -----------------------------------
                # 🔁 MERGE FOR FLATTENED ITEMS
                # -----------------------------------
                key = line.menu_item_id  # 🔥 change if you want (id + notes)

                if key in merged_items:
                    merged_items[key]["qty"] += line.qty
                    merged_items[key]["item_total"] += item_total
                else:
                    merged_items[key] = {
                        "item_id": line.menu_item_id,
                        "name": line.name,
                        "qty": line.qty,
                        "price": float(line.rate),
                        "item_total": item_total,
                    }

                # -----------------------------------
                # 📦 KOT-WISE ITEMS
                # -----------------------------------
                items_data.append({
                    "kot_id": kot.id,
                    "item_id": line.menu_item_id,
                    "name": line.name,
                    "qty": line.qty,
                    "price": float(line.rate),
                    "item_total": item_total,
                    "status": line.status,
                    "notes": line.notes,
                })

            cart_total += kot_total

            kots_data.append({
                "id": kot.id,
                "kot_number": kot.kot_number,
                "status": kot.status,
                "kot_total": round(kot_total, 2),
                "items": items_data,
                "notes": kot.notes,
            })

        # -----------------------------------
        # 🔁 FINAL FLATTENED ITEMS
        # -----------------------------------
        flattened_items = list(merged_items.values())

        # -----------------------------------
        # 📤 RESPONSE
        # -----------------------------------
        data = {
            "table_id": table.id,
            "table_name": table.name,
            "location": table.location.name if table.location else None,
            "customer_id": kots.first().customer_id,
            "cart_total": round(cart_total, 2),
            "kots": kots_data,
            "flattened_items": flattened_items,
        }

        return Response(
            {
                "status": True,
                "message": "Billing session fetched successfully",
                "data": data,
            },
            status=status.HTTP_200_OK,
        )


class ClearBillingSessionAPIView(BaseAPIView):
    """
    Clear active billing KOTs (non-billed) for a table.
    Optimized queries + useful delete summary + reset kot_sequence.
    """
    feature_name = "clear_billing_session"

    def delete(self, request, table_id):

        # -----------------------------------------------------------
        # 1️⃣ Fetch table safely
        # -----------------------------------------------------------
        try:
            table = Table.objects.get(id=table_id)
        except Table.DoesNotExist:
            return Response(
                {"status": False, "message": "Invalid table ID"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # -----------------------------------------------------------
        # 2️⃣ Fetch NON-BILLED KOTs (optimized query)
        # -----------------------------------------------------------
        kots_qs = (
            KOT.objects
            .filter(table_id=table_id)
            .exclude(status="billed")
            .only("id", "kot_number")         # fetch only essential fields
        )

        kots_list = list(kots_qs.values("id", "kot_number"))

        if not kots_list:
            # Reset kot_sequence even if there are no active KOTs
            table.kot_sequence = 0
            table.save(update_fields=["kot_sequence"])

            return Response(
                {
                    "status": True,
                    "message": f"No active KOTs to clear for table {table_id}",
                    "deleted_kots": 0,
                    "deleted_kot_ids": [],
                    "deleted_kot_numbers": [],
                    "deleted_kot_lines": 0,
                    "deleted_kot_line_ids": [],
                    "kot_sequence_reset": True,
                },
                status=status.HTTP_200_OK
            )

        kot_ids = [k["id"] for k in kots_list]
        kot_numbers = [k["kot_number"] for k in kots_list]

        # -----------------------------------------------------------
        # 3️⃣ Fetch KOTLine IDs (optimized)
        # -----------------------------------------------------------
        kot_line_ids = list(
            KOTLine.objects
            .filter(kot_id__in=kot_ids)
            .values_list("id", flat=True)
        )

        # -----------------------------------------------------------
        # 4️⃣ DELETE KOTs (cascades to KOTLines)
        # -----------------------------------------------------------
        KOT.objects.filter(id__in=kot_ids).delete()

        # -----------------------------------------------------------
        # 5️⃣ RESET KOT SEQUENCE
        # -----------------------------------------------------------
        table.kot_sequence = 0
        table.save(update_fields=["kot_sequence"])

        # -----------------------------------------------------------
        # 6️⃣ Final Response
        # -----------------------------------------------------------
        return Response(
            {
                "status": True,
                "message": f"Billing session cleared for table {table_id}",

                "deleted_kots": len(kot_ids),
                "deleted_kot_ids": kot_ids,
                "deleted_kot_numbers": kot_numbers,

                "deleted_kot_lines": len(kot_line_ids),
                "deleted_kot_line_ids": kot_line_ids,

                "kot_sequence_reset": True,
            },
            status=status.HTTP_200_OK,
        )



# class AddKOTAPIView(BaseAPIView):
#     feature_name = "add_kot"

#     @transaction.atomic
#     def post(self, request):
#         table_id = request.data.get("table_id")
#         customer_id = request.data.get("customer_id")
#         items = request.data.get("items", [])

#         if not table_id:
#             return Response(
#                 {"status": False, "message": "table_id is required"},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         if not items:
#             return Response(
#                 {"status": False, "message": "items are required"},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         # -----------------------------------
#         # 🪑 GET TABLE
#         # -----------------------------------
#         try:
#             table = Table.objects.select_related("location").get(id=table_id)
#         except Table.DoesNotExist:
#             return Response(
#                 {"status": False, "message": "Invalid table ID"},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         # -----------------------------------
#         # 📦 BULK FETCH MENU ITEMS
#         # -----------------------------------
#         item_ids = [item.get("id") for item in items if item.get("id")]
#         menu_items_map = {
#             m.id: m
#             for m in MenuItem.objects.filter(id__in=item_ids)
#         }

#         updated_items = []
#         new_items_data = []

#         # -----------------------------------
#         # 🔍 FETCH ACTIVE KOTs
#         # -----------------------------------
#         active_kots = list(
#             KOT.objects.filter(table_id=table_id)
#             .exclude(status__in=["served", "billed"])
#             .order_by("-created_at")
#         )

#         # -----------------------------------
#         # 🔁 PROCESS ITEMS
#         # -----------------------------------
#         for item in items:
#             item_id = item.get("id")
#             if not item_id:
#                 continue

#             menu_item = menu_items_map.get(item_id)
#             if not menu_item:
#                 continue

#             qty = int(item.get("qty", 1))
#             price = Decimal(menu_item.price)
#             found = False
#             notes = item.get("notes", "")

#             # 🔄 CHECK EXISTING KOT LINES
#             for kot in active_kots:
#                 kot_line = KOTLine.objects.filter(
#                     kot=kot,
#                     menu_item_id=menu_item.id
#                 ).first()

#                 if kot_line:
#                     kot_line.qty += qty
#                     # ✅ update notes if provided
#                     if notes:
#                         kot_line.notes = notes
#                     kot_line.save(update_fields=["qty", "notes"])
#                     updated_items.append(menu_item.name)
#                     found = True
#                     break

#             # ➕ ADD NEW ITEM
#             if not found:
#                 new_items_data.append({
#                     "menu_item": menu_item,
#                     "qty": qty,
#                     "price": price,
#                     "name": menu_item.name,
#                     "notes": notes,
#                 })

#         # ❌ NOTHING TO PROCESS
#         if not updated_items and not new_items_data:
#             return Response(
#                 {"status": False, "message": "No valid or new menu items found"},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         new_kot_created = False

#         # -----------------------------------
#         # 🆕 CREATE NEW KOT IF REQUIRED
#         # -----------------------------------
#         if new_items_data:
#             next_kot_number = table.kot_sequence + 1
#             kot_number = f"KOT-{next_kot_number}"

#             new_kot = KOT.objects.create(
#                 kot_number=kot_number,
#                 table=table,
#                 location=table.location,
#                 customer_id=customer_id,
#                 status="pending",
#             )
#             new_kot_created = True

#             # 🔢 UPDATE SEQUENCE
#             table.kot_sequence = next_kot_number
#             table.save(update_fields=["kot_sequence"])

#             # 🧾 CREATE KOT LINES
#             kot_lines = [
#                 KOTLine(
#                     kot=new_kot,
#                     menu_item=data["menu_item"],
#                     name=data["name"],
#                     qty=data["qty"],
#                     rate=data["price"],
#                     status="pending",
#                     notes=data.get("notes", ""),
#                 )
#                 for data in new_items_data
#             ]
#             KOTLine.objects.bulk_create(kot_lines)

#             active_kots.insert(0, new_kot)

#         # -----------------------------------
#         # 📤 BUILD RESPONSE
#         # -----------------------------------
#         response_kots = []

#         for kot in active_kots:
#             lines = KOTLine.objects.filter(kot=kot)

#             kot_total = sum(float(l.qty * l.rate) for l in lines)

#             response_kots.append({
#                 "id": kot.id,
#                 "kot_number": kot.kot_number,
#                 "status": kot.status,
#                 "kot_total": kot_total,
#                 "items": [
#                     {
#                         "item_id": line.menu_item_id,
#                         "name": line.name,
#                         "qty": line.qty,
#                         "price": float(line.rate),
#                         "item_total": float(line.qty * line.rate),
#                         "notes": line.notes,
#                     }
#                     for line in lines
#                 ]
#             })

#         return Response(
#             {
#                 "status": True,
#                 "message": (
#                     "KOT created successfully"
#                     if new_kot_created
#                     else "KOT updated successfully"
#                 ),
#                 "data": {
#                     "table_id": table.id,
#                     "location": table.location.name,
#                     "customer_id": customer_id,
#                     "kots": response_kots,
#                 },
#                 "updated_items": updated_items,
#                 "new_kot_created": new_kot_created,
#             },
#             status=status.HTTP_200_OK,
#         )


class AddKOTAPIView(BaseAPIView):
    feature_name = "add_kot"

    @transaction.atomic
    def post(self, request):
        table_id = request.data.get("table_id")
        customer_id = request.data.get("customer_id")
        items = request.data.get("items", [])

        # -----------------------------------
        # ✅ VALIDATIONS
        # -----------------------------------
        if not table_id:
            return Response(
                {"status": False, "message": "table_id is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not items:
            return Response(
                {"status": False, "message": "items are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # -----------------------------------
        # 🪑 GET TABLE
        # -----------------------------------
        try:
            table = Table.objects.select_related("location").get(id=table_id)
        except Table.DoesNotExist:
            return Response(
                {"status": False, "message": "Invalid table ID"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # -----------------------------------
        # 📦 FETCH MENU ITEMS
        # -----------------------------------
        item_ids = [item.get("id") for item in items if item.get("id")]

        menu_items_map = {
            m.id: m
            for m in MenuItem.objects.filter(id__in=item_ids)
        }

        # -----------------------------------
        # 🆕 PREPARE NEW ITEMS (NO MERGE)
        # -----------------------------------
        new_items_data = []

        for item in items:
            item_id = item.get("id")
            if not item_id:
                continue

            menu_item = menu_items_map.get(item_id)
            if not menu_item:
                continue

            qty = int(item.get("qty", 1))
            price = Decimal(menu_item.price)
            notes = item.get("notes", "")

            new_items_data.append({
                "menu_item": menu_item,
                "qty": qty,
                "price": price,
                "name": menu_item.name,
                "notes": notes,
            })

        if not new_items_data:
            return Response(
                {"status": False, "message": "No valid menu items found"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # -----------------------------------
        # 🆕 CREATE NEW KOT (ALWAYS)
        # -----------------------------------
        next_kot_number = table.kot_sequence + 1
        kot_number = f"KOT-{next_kot_number}"

        new_kot = KOT.objects.create(
            kot_number=kot_number,
            table=table,
            location=table.location,
            customer_id=customer_id,
            status="pending",
        )

        # 🔢 UPDATE TABLE SEQUENCE
        table.kot_sequence = next_kot_number
        table.save(update_fields=["kot_sequence"])

        # -----------------------------------
        # 🧾 CREATE KOT LINES
        # -----------------------------------
        kot_lines = [
            KOTLine(
                kot=new_kot,
                menu_item=data["menu_item"],
                name=data["name"],
                qty=data["qty"],
                rate=data["price"],
                status="pending",
                notes=data.get("notes", ""),
            )
            for data in new_items_data
        ]

        KOTLine.objects.bulk_create(kot_lines)

        # -----------------------------------
        # 📤 RESPONSE
        # -----------------------------------
        lines = KOTLine.objects.filter(kot=new_kot)

        kot_total = sum(float(l.qty * l.rate) for l in lines)

        response_kot = {
            "id": new_kot.id,
            "kot_number": new_kot.kot_number,
            "status": new_kot.status,
            "kot_total": kot_total,
            "items": [
                {
                    "item_id": line.menu_item_id,
                    "name": line.name,
                    "qty": line.qty,
                    "price": float(line.rate),
                    "item_total": float(line.qty * line.rate),
                    "notes": line.notes,
                }
                for line in lines
            ]
        }

        return Response(
            {
                "status": True,
                "message": "KOT created successfully",
                "data": {
                    "table_id": table.id,
                    "location": table.location.name,
                    "customer_id": customer_id,
                    "kot": response_kot,
                },
            },
            status=status.HTTP_200_OK,
        )



class UpdateKOTDetailAPIView(BaseAPIView):
    feature_name = "update_kot_status"

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        table_id = request.data.get("table_id")
        kot_id = request.data.get("kot_id")
        new_status = request.data.get("status")  # optional
        items = request.data.get("items", [])

        # -----------------------------
        # VALIDATION
        # -----------------------------
        if not table_id or not kot_id:
            return Response(
                {"status": False, "message": "table_id and kot_id are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # ✅ status optional but restricted
        if new_status is not None and new_status != "served":
            return Response(
                {"status": False, "message": "KOT status accepts only 'served'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # -----------------------------
        # FETCH KOT
        # -----------------------------
        try:
            kot = (
                KOT.objects
                .select_related("table", "location", "customer")
                .get(id=kot_id, table_id=table_id)
            )
        except KOT.DoesNotExist:
            return Response(
                {"status": False, "message": "KOT not found for this table."},
                status=status.HTTP_404_NOT_FOUND
            )

        if kot.status == "billed":
            return Response(
                {"status": False, "message": "Cannot update billed KOT."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # -----------------------------
        # UPDATE ITEMS (OLD LOGIC KEPT)
        # -----------------------------
        for item in items:
            item_id = item.get("item_id")
            qty = item.get("qty")
            item_status = item.get("status")

            if not item_id or qty is None:
                continue

            if qty <= 0:
                return Response(
                    {"status": False, "message": "Quantity must be greater than 0."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            lines = KOTLine.objects.filter(kot=kot, menu_item_id=item_id)

            if not lines.exists():
                return Response(
                    {"status": False, "message": f"Item {item_id} not found in KOT."},
                    status=status.HTTP_404_NOT_FOUND
                )

            first_line = lines.order_by("created_at").first()
            first_line.qty = qty

            if item_status:
                first_line.status = item_status

            first_line.save(update_fields=["qty", "status"])
            lines.exclude(id=first_line.id).delete()

        # -----------------------------
        # IF KOT MARKED AS SERVED
        # -----------------------------
        if new_status == "served":
            KOTLine.objects.filter(kot=kot).update(status="served")

            kot.status = "served"
            kot.save(update_fields=["status"])

        # -----------------------------
        # FETCH UPDATED DATA
        # -----------------------------
        lines = KOTLine.objects.filter(kot=kot).order_by("created_at")

        kot_total = sum(float(l.qty * l.rate) for l in lines)

        items_data = [
            {
                "line_id": line.id,
                "item_id": line.menu_item_id,
                "name": line.name,
                "qty": line.qty,
                "price": float(line.rate),
                "item_total": float(line.qty * line.rate),
                "status": line.status,
                "notes": line.notes,
            }
            for line in lines
        ]

        data = {
            "kot_id": kot.id,
            "kot_number": kot.kot_number,
            "status": kot.status,
            "kot_total": kot_total,
            "items": items_data,
            "location": kot.location.name if kot.location else None,
            "table_id": kot.table.id,
            "table_name": kot.table.name,
            "customer_id": kot.customer_id,
            "customer_name": kot.customer.name if kot.customer else None,
        }

        return Response(
            {
                "status": True,
                "message": f"KOT {kot.kot_number} updated successfully.",
                "data": data,
            },
            status=status.HTTP_200_OK,
        )
    


# class RemoveKOTFromCacheAPIView(BaseAPIView):
#     """
#     Removes a specific KOT from the cached billing session of a table.
#     """
#     feature_name = "remove_kot_from_cache"
#     def delete(self, request):
#         table_id = request.data.get("table_id")
#         kot_number = request.data.get("kot_number")

#         if not table_id or not kot_number:
#             return Response(
#                 {"status": False, "message": "table_id and kot_number are required"},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         cache_key = f"billing:table:{table_id}"
#         session = cache.get(cache_key)

#         if not session:
#             return Response(
#                 {"status": False, "message": "No active session found for this table"},
#                 status=status.HTTP_404_NOT_FOUND,
#             )

#         kots = session.get("kots", [])
#         existing_count = len(kots)

#         # 🔍 Filter out the KOT to remove
#         updated_kots = [kot for kot in kots if kot.get("kot_number") != kot_number]

#         if len(updated_kots) == existing_count:
#             return Response(
#                 {"status": False, "message": f"KOT '{kot_number}' not found in cache"},
#                 status=status.HTTP_404_NOT_FOUND,
#             )

#         # 🧹 Update or delete session
#         if updated_kots:
#             session["kots"] = updated_kots
#             cache.set(cache_key, session, timeout=settings.CACHE_TIMEOUT)
#         else:
#             cache.delete(cache_key)

#         return Response(
#             {
#                 "status": True,
#                 "message": f"KOT '{kot_number}' removed successfully",
#                 "remaining_kots": len(updated_kots),
#             },
#             status=status.HTTP_200_OK,
#         )


class LocationWiseKOTAPIView(BaseAPIView):
    feature_name = "location_wise_kot_list"

    def get(self, request, location_id):

        # 1️⃣ Validate location
        try:
            location = Location.objects.get(id=location_id)
        except Location.DoesNotExist:
            return Response(
                {"status": False, "message": "Invalid location ID"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 2️⃣ Today's timestamps
        today = timezone.now().date()
        start_of_day = timezone.make_aware(datetime.combine(today, datetime.min.time()))
        end_of_day = timezone.make_aware(datetime.combine(today, datetime.max.time()))

        ACTIVE_KOT_STATUS = ["pending", "cooking", "cooked"]
        ACTIVE_LINE_STATUS = ["pending", "cooking", "cooked"]

        # 3️⃣ Fetch all today's ACTIVE KOTs
        kots = (
            KOT.objects.filter(
                location_id=location_id,
                created_at__range=(start_of_day, end_of_day),
                status__in=ACTIVE_KOT_STATUS,
            )
            .select_related("table", "customer")
            .prefetch_related("lines")
            .order_by("-created_at")  # Newest first for FIFO logic
        )

        final_list = []
        total_pending_kots = 0
        pending_per_table = defaultdict(int)  # <-- NEW FEATURE

        # 4️⃣ Process each KOT
        for kot in kots:

            kot_lines = kot.lines.all()
            has_pending = kot_lines.filter(status__in=ACTIVE_LINE_STATUS).exists()

            # Count pending ONLY if lines show it's pending
            if has_pending:
                total_pending_kots += 1
                pending_per_table[kot.table_id] += 1  # <-- COUNT PER TABLE

            # Build KOT items
            items = []
            kot_total = 0

            for line in kot_lines:
                line_total = float(line.qty * line.rate)
                kot_total += line_total

                items.append({
                    "item_id": line.menu_item_id,
                    "name": line.name,
                    "qty": line.qty,
                    "price": float(line.rate),
                    "item_total": line_total,
                    "status": line.status,
                    "notes": line.notes,
                })

            # Append full KOT info
            final_list.append({
                "kot_id": kot.id,
                "kot_number": kot.kot_number,
                "status": kot.status,
                "notes": kot.notes,
                "created_at": kot.created_at,
                "kot_total": kot_total,

                "table_id": kot.table_id,
                "table_name": kot.table.name if kot.table else None,

                "customer_id": kot.customer_id,
                "customer_name": kot.customer.name if kot.customer else None,

                "total_items": len(items),
                "items": items,
            })

        # 🧾 Convert defaultdict → normal dict for JSON
        pending_per_table = dict(pending_per_table)

        # 5️⃣ Final response
        return Response(
            {
                "status": True,
                "message": "Today's KOT list fetched successfully",
                "data": {
                    "location_id": location_id,
                    "location_name": location.name,
                    "total_pending_kots": total_pending_kots,
                    "pending_per_table": pending_per_table,   # <-- NEW
                    "kots": final_list,
                },
            },
            status=status.HTTP_200_OK,
        )



# Generate Final Invoice
class FinalizeInvoiceAPIView(BaseAPIView):
    feature_name = "finalize_invoice"

    @transaction.atomic
    def post(self, request):
        table_id = request.data.get("table_id")
        discount = Decimal(request.data.get("discount", 0))
        discount_type = request.data.get("discount_type", "fixed")
        paid_amount = Decimal(request.data.get("paid_amount", 0))
        payment_type = request.data.get("payment_type", "cash")

        if not table_id:
            return Response(
                {"status": False, "message": "table_id is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 🔍 Fetch table & location
        try:
            table = Table.objects.select_related("location").get(id=table_id)
        except Table.DoesNotExist:
            return Response(
                {"status": False, "message": "Invalid table ID"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        location = table.location

        # 🔍 Fetch KOTs
        # all_kots = KOT.objects.filter(table_id=table_id).order_by("created_at")
        all_kots = (
            KOT.objects
            .select_related("table", "location", "customer")
            .prefetch_related(
                Prefetch(
                    "lines",
                    queryset=KOTLine.objects.select_related("menu_item")
                )
            )
            .filter(table_id=table_id)
            .order_by("created_at")
        )


        if not all_kots.exists():
            return Response(
                {"status": False, "message": "No active KOTs found"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # pending_kots = all_kots.exclude(status="served")
        pending_kots = all_kots.filter(status="pending")
        print(pending_kots)
        if pending_kots.exists():
            return Response(
                {"status": False, "message": "Cannot finalize — some KOTs are pending"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        served_kots = all_kots.filter(status="served")
        if not served_kots.exists():
            return Response(
                {"status": False, "message": "No served KOTs available"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # =====================================================
        # CREATE INVOICE
        # =====================================================
        location = table.location

        bill_book = (
            BillBook.objects
            .filter(location=location, is_active=True)
            .first()
        )

        if not bill_book:
            return Response(
                {"status": False, "message": "No active bill book for this location"},
                status=status.HTTP_400_BAD_REQUEST
            )
        invoice = Invoice.objects.create(
            customer_id=served_kots.first().customer_id,
            discount=discount,
            discount_type=discount_type,
            paid_amount=paid_amount,
            payment_type=payment_type,
            bill_book=bill_book,
        )

        merged_items = {}

        # =====================================================
        # CREATE INVOICE LINES (MERGED)
        # =====================================================
        for kot in served_kots:
            for line in KOTLine.objects.filter(kot=kot):
                key = line.menu_item_id
                qty = Decimal(line.qty)
                rate = Decimal(line.rate)
                total = qty * rate

                if key in merged_items:
                    merged_items[key]["qty"] += qty
                    merged_items[key]["line_total"] += total
                else:
                    merged_items[key] = {
                        "menu_item": line.menu_item,
                        "name": line.name,
                        "qty": qty,
                        "rate": rate,
                        "line_total": total,
                    }

            invoice.kot_refs.add(kot)

        # =====================================================
        # INSERT MERGED INVOICE LINES
        # =====================================================
        sub_total = Decimal(0)
        for item in merged_items.values():
            sub_total += item["line_total"]
            InvoiceLine.objects.create(
                invoice=invoice,
                menu_item=item["menu_item"],
                name=item["name"],
                qty=item["qty"],
                rate=item["rate"],
                line_total=item["line_total"],
            )

        # =====================================================
        # TAX CALCULATION
        # =====================================================
        tax_total = Decimal(0)
        taxes = location.taxes.filter(is_active=True)

        for tax in taxes:
            if tax.calculation_type == "percentage":
                tax_total += (sub_total * tax.tax_value) / Decimal(100)
            else:
                tax_total += tax.tax_value

        # =====================================================
        # DISCOUNT
        # =====================================================
        discount_amount = (
            (sub_total * discount) / Decimal(100)
            if discount_type == "percentage"
            else discount
        )

        # =====================================================
        # FINAL TOTAL
        # =====================================================
        invoice.sub_total = sub_total
        invoice.tax_total = tax_total
        invoice.total = sub_total + tax_total - discount_amount
        invoice.save()

        # =====================================================
        # AMOUNT DUE
        # =====================================================
        amount_due = invoice.total - invoice.paid_amount
        if amount_due < 0:
            amount_due = Decimal(0)

        # =====================================================
        # MARK KOTs AS BILLED
        # =====================================================
        served_kots.update(status="billed")

        # =====================================================
        # RESET KOT SEQUENCE FOR TABLE
        # =====================================================
        table.kot_sequence = 0
        table.save(update_fields=["kot_sequence"])

        return Response(
            {
                "status": True,
                "message": "Invoice finalized successfully",
                "invoice_id": invoice.id,
                "sub_total": float(sub_total),
                "tax_total": float(tax_total),
                "discount": float(discount_amount),
                "total": float(invoice.total),
                "paid_amount": float(invoice.paid_amount),
                "amount_due": float(amount_due),
            },
            status=status.HTTP_201_CREATED,
        )



# Add item directly to invoice
class AddItemToInvoiceAPIView(BaseAPIView):

    feature_name = "add_item_to_invoice"

    @transaction.atomic
    def post(self, request):
        invoice_id = request.data.get("invoice_id")
        items = request.data.get("items", [])

        # 🧾 Validate invoice
        try:
            invoice = Invoice.objects.select_for_update().get(id=invoice_id)
        except Invoice.DoesNotExist:
            return Response({"status":False,"message": "Invoice not found"}, status=404)

        if not items:
            return Response({"status":False,"message": "No items provided"}, status=400)

        added_items = []
        updated_items = []

        for item_data in items:
            menu_value = item_data.get("menu_item")
            qty = int(item_data.get("qty", 1))

            if not menu_value:
                continue

            # 🍽️ Find menu item (by code or name)
            menu_item = (
                MenuItem.objects.filter(code__iexact=menu_value).first()
                or MenuItem.objects.filter(name__iexact=menu_value).first()
            )

            if not menu_item:
                continue

            price = Decimal(menu_item.price)
            qty_decimal = Decimal(qty)
            line_total = price * qty_decimal

            # 🔍 Check if item already exists in invoice lines
            existing_line = InvoiceLine.objects.filter(
                invoice=invoice, menu_item=menu_item
            ).first()

            if existing_line:
                existing_line.qty += qty
                existing_line.line_total = Decimal(existing_line.qty) * price
                existing_line.save()
                updated_items.append(menu_item.name)
            else:
                InvoiceLine.objects.create(
                    invoice=invoice,
                    menu_item=menu_item,
                    name=menu_item.name,
                    qty=qty,
                    rate=price,
                    line_total=line_total,
                )
                added_items.append(menu_item.name)

        # 💰 Update invoice totals
        all_lines = InvoiceLine.objects.filter(invoice=invoice)
        sub_total = sum(line.line_total for line in all_lines)
        invoice.sub_total = sub_total
        invoice.total = sub_total
        invoice.save()

        return Response(
            {   
                "status":True,
                "message": "Items processed successfully",
                "invoice_id": invoice.id,
                "added_items": added_items,
                "updated_items": updated_items,
                "new_total": float(invoice.total),
            },
            status=status.HTTP_200_OK,
        )
    


class LocationWiseTableListAPIView(BaseAPIView):
    """
    Returns all tables grouped by their location,
    including whether a billing session is running.
    """
    feature_name = "location_wise_table_list"
    public = True

    def get(self, request):

        # Subquery to check active KOT exists
        active_kot_subquery = KOT.objects.filter(
            table_id=OuterRef('pk')
        ).exclude(
            status__in=["billed"]
        )

        locations = Location.objects.prefetch_related(
            'tables'
        ).all()

        data = []

        for location in locations:
            tables = location.tables.annotate(
                is_running=Exists(active_kot_subquery)
            )

            sorted_tables = sorted(
                tables,
                key=lambda t: int(''.join(filter(str.isdigit, t.name)) or 0)
            )

            tables_data = []

            for table in sorted_tables:
                tables_data.append({
                    "id": table.id,
                    "name": table.name,
                    "seats": table.seats,
                    "is_bookable": table.is_bookable,
                    "is_running": table.is_running,  # ✅ DB-based
                })

            data.append({
                "location_id": location.id,
                "location_name": location.name,
                "location_type": location.location_type,
                "capacity": location.capacity,
                "tables": tables_data,
            })

        return Response(
            {
                "status": True,
                "message": "Location-wise table list fetched successfully",
                "data": data,
            },
            status=status.HTTP_200_OK,
        )
    


class InvoiceAPIView(BaseAPIView):
    """
    Print-ready Invoice API
    - JSON by default
    - PDF if ?format=pdf
    """
    feature_name = "bill_invoice_list"

    def get_table_location(self, invoice):
        kot = invoice.kot_refs.select_related("table__location").first()
        if not kot:
            return None, None

        table = kot.table
        location = table.location if table else None
        return table, location

    def clean_invoice_data(self, serializer):
        data = serializer.data
        data.pop("discount", None)
        data.pop("discount_type", None)
        return data

    def get(self, request, invoice_id=None):
        output_format = request.query_params.get("output")  

        # =====================================================
        # 🔹 SINGLE INVOICE
        # =====================================================
        if invoice_id:
            invoice = get_object_or_404(
                Invoice.objects.prefetch_related(
                    "lines",
                    "kot_refs__table__location"
                ),
                id=invoice_id
            )

            table, location = self.get_table_location(invoice)

            discount_info = get_discount_info(invoice)
            tax_info = get_invoice_taxes(invoice)
            summary = get_summary(invoice, discount_info)

            # =====================================================
            # 🔸 PDF MODE
            # =====================================================
            if output_format == "pdf":
                print(invoice.lines.all())
                context = {
                    "invoice": invoice,
                    "lines": invoice.lines.all(),
                    "table": table,
                    "location": location,
                    "taxes": tax_info,
                    "summary": summary,
                }

                html_string = render_to_string("invoice_thermal.html", context)
                pdf = HTML(string=html_string).write_pdf()

                response = HttpResponse(pdf, content_type="application/pdf")
                response["Content-Disposition"] = (
                    f'inline; filename="invoice_{invoice.invoice_number}.pdf"'
                )
                return response

            # =====================================================
            # 🔸 JSON MODE (DEFAULT)
            # =====================================================
            serializer = GetInvoiceSerializer(invoice)
            invoice_data = self.clean_invoice_data(serializer)

            return Response({
                "status": True,
                "message": "Invoice details fetched successfully",
                "data": {
                    "invoice": invoice_data,
                    "discount_info": discount_info,
                    "tax_info": tax_info,
                    "summary": summary,
                    "table_info": {
                        "id": table.id,
                        "name": table.name,
                    } if table else None,
                    "location_info": {
                        "id": location.id,
                        "name": location.name,
                    } if location else None,
                }
            }, status=status.HTTP_200_OK)

        # =====================================================
        # 🔹 ALL INVOICES (JSON ONLY)
        # =====================================================
        invoices = Invoice.objects.prefetch_related(
            "lines",
            "kot_refs__table__location"
        ).order_by("-issue_date")

        data = []
        for invoice in invoices:
            serializer = GetInvoiceSerializer(invoice)
            invoice_data = self.clean_invoice_data(serializer)
            table, location = self.get_table_location(invoice)

            discount_info = get_discount_info(invoice)

            data.append({
                "invoice": invoice_data,
                "discount_info": discount_info,
                "tax_info": get_invoice_taxes(invoice),
                "summary": get_summary(invoice, discount_info),
                "table_info": {
                    "id": table.id,
                    "name": table.name,
                } if table else None,
                "location_info": {
                    "id": location.id,
                    "name": location.name,
                } if location else None,
            })

        return Response({
            "status": True,
            "message": "All invoices fetched successfully",
            "data": data,
        }, status=status.HTTP_200_OK)
    



class FeatureListAPIView(APIView):

    def get(self, request):
        feature_data = collect_all_features()  # returns present + missing list

        # Convert missing items to list of dicts → { name: "x", code: "x" }
        missing_feature_dicts = [
            {"name": name.replace("_", " ").title(), "code": name}
            for name in feature_data["missing"]
        ]

        created = sync_features_and_assign_to_admin(
            feature_data["present"] + missing_feature_dicts
        )

        return Response({
            "status": True,
            "message": "Features synced & admin permissions updated",
            "created_features": created,
            "data": {
                "present": feature_data["present"],
                "missing": feature_data["missing"],
            }
        })

    

class DropdownDataAPIView(BaseAPIView):
    # feature_name = "roles"   # admin-level access
    public = True

    ALLOWED_TYPES = {
        "roles": (Role, AllRolesSerializer),
        "features": (Feature, AllFeatureSerializer),
        "users": (User, AllUserSerializer),
        "statuses": ("statuses", None),
    }

    def get(self, request, type):
        if type not in self.ALLOWED_TYPES:
            raise ValidationError({
                "status": False,
                "message": f"Invalid dropdown type: {type}"
            })

        # -----------------------------
        # HANDLE STATUS DROPDOWN
        # -----------------------------
        if type == "statuses":
            data = [
                {"key": key, "label": label}
                for key, label in KOT.STATUS_CHOICES
                if key != "billed"
            ]

            return Response(
                {
                    "status": True,
                    "message": "Statuses dropdown fetched successfully",
                    "data": data
                },
                status=status.HTTP_200_OK
            )

        # -----------------------------
        # NORMAL FLOW
        # -----------------------------
        model, serializer_class = self.ALLOWED_TYPES[type]
        queryset = model.objects.all()

        return Response(
            {
                "status": True,
                "message": f"{type.capitalize()} dropdown fetched successfully",
                "data": serializer_class(queryset, many=True).data
            },
            status=status.HTTP_200_OK
        )