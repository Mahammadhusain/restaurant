from django.template.loader import render_to_string
from django.urls import get_resolver
from decimal import Decimal
from django.contrib import admin
from rest_framework.exceptions import PermissionDenied
from django.contrib.auth.models import AnonymousUser
from rest_framework.views import APIView
from userapp.models import *
from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination

# Global Pagination Class
class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response_data(self, data):
        return {
            "count": self.page.paginator.count,
            "rows_per_page": self.get_page_size(self.request),
            "total_pages": self.page.paginator.num_pages,
            "current_page": self.page.number,
            "next": self.get_next_link(),
            "previous": self.get_previous_link(),
            "results": data,
        }

# Global Response Mixin
class ResponseMixin:
    def success(self, message, data=None, status_code=200):
        return Response(
            {"status": True, "message": message, "data": data},
            status=status_code
        )

    def error(self, message, status_code=400):
        return Response(
            {"status": False, "message": message},
            status=status_code
        )


# Global BaseModel ViewSet
class BaseModelViewSet(ResponseMixin, viewsets.ModelViewSet):
    """
    Generic ViewSet for BaseModel models.
    - Auto sets created_by / updated_by
    - Standard response format
    - Feature-based permission enforcement (RBAC)
    """

    pagination_class = StandardResultsSetPagination

    # 🔐 RBAC CONFIG
    feature_name = None          # REQUIRED for protected actions
    feature_action = None        # OPTIONAL override

    public = False               # Entire ViewSet public
    public_actions = []          # 👈 e.g. ["list", "retrieve"]

    VIEWSET_ACTION_MAP = {
        "list": "view",
        "retrieve": "view",
        "create": "add",
        "update": "edit",
        "partial_update": "edit",
        "destroy": "delete",
    }

    # =====================================================
    # 🔐 PERMISSION CHECK
    # =====================================================
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)

        action = self.action
        user = request.user

        # 🧠 Resolve feature action FIRST
        permission_action = (
            self.feature_action
            or self.VIEWSET_ACTION_MAP.get(action)
        )

        # 🧾 Audit log (NOW SAFE)
        print("==========================================")
        print(
            f"API HIT | "
            f"viewset={self.__class__.__name__} | "
            f"drf_action={action} | "
            f"feature_name={self.feature_name} | "
            f"permission={permission_action} | "
            f"user={getattr(user, 'email', None)}"
        )
        print("==========================================")

        # 🌍 PUBLIC ACCESS
        if self.public or action in self.public_actions:
            self._public_audit_log(request)
            return

        # 🔒 AUTH CHECK
        if not user or isinstance(user, AnonymousUser) or not user.is_authenticated:
            raise PermissionDenied({
                "status": False,
                "message": "Authentication required"
            })

        # 🚨 feature_name must be defined
        if not self.feature_name:
            raise PermissionDenied({
                "status": False,
                "message": "Permission not configured for this API"
            })

        # 🚨 permission_action must exist
        if not permission_action:
            raise PermissionDenied({
                "status": False,
                "message": "Permission action not configured"
            })

        # 🚨 Feature must exist
        if not Feature.objects.filter(code=self.feature_name).exists():
            raise PermissionDenied({
                "status": False,
                "message": f"Invalid feature: {self.feature_name}"
            })

        # 🔐 RBAC CHECK
        if not user.has_feature_permission(
            self.feature_name,
            permission_action
        ):
            raise PermissionDenied({
                "status": False,
                "message": "You do not have permission to perform this action"
            })
        

    # =====================================================
    # 🌍 PUBLIC AUDIT LOG
    # =====================================================
    def _public_audit_log(self, request):
        print(
            f"PUBLIC API HIT | "
            f"viewset={self.__class__.__name__} | "
            f"drf_action={self.action} | "
            f"ip={request.META.get('REMOTE_ADDR')}"
        )

    # =====================================================
    # CREATE
    # =====================================================
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return self.error(serializer.errors)

        instance = self.perform_create(serializer)

        return self.success(
            f"{self.queryset.model.__name__} created successfully.",
            self.get_serializer(instance).data
        )

    # =====================================================
    # UPDATE
    # =====================================================
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data)

        if not serializer.is_valid():
            return self.error(serializer.errors)

        instance = self.perform_update(serializer)

        return self.success(
            f"{self.queryset.model.__name__} updated successfully.",
            self.get_serializer(instance).data
        )

    # =====================================================
    # PARTIAL UPDATE
    # =====================================================
    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=True
        )

        if not serializer.is_valid():
            return self.error(serializer.errors)

        instance = self.perform_update(serializer)

        return self.success(
            f"{self.queryset.model.__name__} updated successfully.",
            self.get_serializer(instance).data
        )

    # =====================================================
    # DELETE
    # =====================================================
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()

        return self.success(
            f"{self.queryset.model.__name__} deleted successfully.",
            None
        )

    # =====================================================
    # RETRIEVE
    # =====================================================
    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()

        return self.success(
            f"{self.queryset.model.__name__} retrieved successfully.",
            self.get_serializer(instance).data
        )

    # =====================================================
    # LIST
    # =====================================================
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)

            return self.success(
                f"{self.queryset.model.__name__} list fetched successfully.",
                self.paginator.get_paginated_response_data(serializer.data)
            )

        serializer = self.get_serializer(queryset, many=True)

        return self.success(
            f"{self.queryset.model.__name__} list fetched successfully.",
            serializer.data
        )

    # =====================================================
    # CREATED_BY / UPDATED_BY
    # =====================================================
    def perform_create(self, serializer):
        return serializer.save(
            created_by=self.request.user,
            updated_by=self.request.user
        )

    def perform_update(self, serializer):
        return serializer.save(
            updated_by=self.request.user
        )
    

# Global BaseAPIView
class BaseAPIView(APIView):
    feature_name = None          # MUST be set for protected methods
    feature_action = None        # Optional override

    public = False               # Entire API public
    public_methods = []          # 👈 Method-level public access

    METHOD_ACTION_MAP = {
        "get": "view",
        "post": "add",
        "put": "edit",
        "patch": "edit",
        "delete": "delete",
    }

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)

        method = request.method.lower()


        # 🌍 PUBLIC ACCESS (skip auth & permission)
        if self.public or method in self.public_methods:
            self._public_audit_log(request)
            return

        user = request.user

        # 🔒 Authentication
        if not user or not user.is_authenticated:
            raise PermissionDenied({
                "status": False,
                "message": "Authentication required"
            })

        print(self.feature_name)
        # 🚨 Feature MUST be declared
        if not self.feature_name:
            raise PermissionDenied({
                "status": False,
                "message": "API access not configured"
            })

        # 🧠 Resolve action
        action = self.feature_action or self.METHOD_ACTION_MAP.get(method)

        # 👤 Audit log (AUTH)
        print("==========================================")
        print(
            f"API HIT | "
            f"view={self.__class__.__name__} | "
            f"method={method} | "
            f"feature_name={self.feature_name} | "
            f"action={action} | "
            f"user={user.email}"
        )
        print("==========================================")

        if not action:
            raise PermissionDenied({
                "status": False,
                "message": "API action not configured"
            })

        


        # 🚨 Feature must exist
        if not Feature.objects.filter(code=self.feature_name).exists():
            raise PermissionDenied({
                "status": False,
                "message": f"Invalid feature: {self.feature_name}"
            })

        # 🔐 Permission enforcement
        if not user.has_feature_permission(self.feature_name, action):
            raise PermissionDenied({
                "status": False,
                "message": "You do not have permission to perform this action"
            })

    def _public_audit_log(self, request):
        print(
            f"PUBLIC API HIT | "
            f"view={self.__class__.__name__} | "
            f"method={request.method.lower()} | "
            f"ip={request.META.get('REMOTE_ADDR')}"
        )


# Base Admin 
class BaseAdmin(admin.ModelAdmin):
    actions = ["activate_selected", "deactivate_selected"]

    def get_queryset(self, request):
        return self.model.all_objects.all()

    def activate_selected(self, request, queryset):
        queryset.update(is_active=True)

    def deactivate_selected(self, request, queryset):
        queryset.update(is_active=False)

    activate_selected.short_description = "✅ Activate selected"
    deactivate_selected.short_description = "❌ Deactivate selected"
        

# -------------------------
# Invoice Helper Functions
# -------------------------
def get_discount_info(invoice):
    if not invoice.discount or invoice.discount == 0:
        return None

    if invoice.discount_type == "percentage":
        amount = (invoice.sub_total * invoice.discount) / Decimal(100)
    else:
        amount = invoice.discount

    return {
        "type": invoice.discount_type,
        "value": str(invoice.discount),
        "amount": str(round(amount, 2)),
    }

# Invoice Tax Calculator
def get_invoice_taxes(invoice):
    """
    Returns CGST / SGST / Other taxes (print-ready)
    """
    taxes_data = []

    first_kot = invoice.kot_refs.select_related("table__location").first()
    if not first_kot or not first_kot.table:
        return taxes_data

    location = first_kot.table.location
    taxes = location.taxes.filter(is_active=True)

    for tax in taxes:
        if tax.calculation_type == "percentage":
            amount = (invoice.sub_total * tax.tax_value) / Decimal(100)
        else:
            amount = tax.tax_value

        taxes_data.append({
            "tax_name": tax.tax_name,
            "tax_type": tax.tax_type,
            "calculation_type": tax.calculation_type,
            "tax_value": str(tax.tax_value),
            "tax_amount": str(round(amount, 2)),
        })

    return taxes_data

# Invoice Summary Calculator
def get_summary(invoice, discount_info):
    discount_amount = Decimal(discount_info["amount"]) if discount_info else Decimal(0)
    balance = invoice.total - invoice.paid_amount

    return {
        "sub_total": str(invoice.sub_total),
        "discount": str(discount_amount),
        "tax": str(invoice.tax_total),
        "grand_total": str(invoice.total),
        "paid": str(invoice.paid_amount),
        "due_amount": str(round(balance, 2)),
    }



# Invoice Invoice Renderer
def render_invoice_html(context):
    """
    Renders thermal invoice HTML
    """
    return render_to_string("invoice_thermal.html", context)




# All Feature Collector
def collect_all_features():
    """
    Collect feature_name (code) from all APIViews and ModelViewSets
    and return:
       1. features that exist in DB (name, code)
       2. features that exist in code but NOT in DB
    """
    resolver = get_resolver()
    feature_codes = set()

    def extract(patterns):
        for pattern in patterns:
            if hasattr(pattern, "url_patterns"):
                extract(pattern.url_patterns)
                continue

            callback = getattr(pattern, "callback", None)
            if not callback:
                continue

            view_class = getattr(callback, "view_class", None)

            # Handle ViewSets (e.g., DRF Router)
            if not view_class and hasattr(callback, "cls"):
                view_class = callback.cls

            if view_class:
                feature_code = getattr(view_class, "feature_name", None)
                if feature_code:
                    feature_codes.add(feature_code)

    extract(resolver.url_patterns)

    # 1️⃣ Features that are present in DB
    present_features = list(
        Feature.objects.filter(code__in=feature_codes).values("id","name", "code")
    )

    # 2️⃣ Extract codes that exist in DB
    db_codes = set(Feature.objects.filter(code__in=feature_codes).values_list("code", flat=True))

    # 3️⃣ Codes present in views but NOT in DB
    missing_features = list(feature_codes - db_codes)

    return {
        "present": present_features,
        "missing": missing_features,
    }

# Feature Sync and Admin Permission Assignment
def sync_features_and_assign_to_admin(feature_data):
    """
    feature_data = list of feature dicts: [{ 'name': 'users', 'code': 'usr' }, ...]
    Creates missing features and assigns all permissions to Admin role.
    """


    # 1. Ensure Admin role exists
    admin_role, _ = Role.objects.get_or_create(
        name="Admin",
        defaults={"description": "Administrator with full access"},
    )

    created_features = []

    for f in feature_data:
        feature_obj, created = Feature.objects.get_or_create(
            code=f["code"],
            defaults={"name": f["name"]}
        )

        if created:
            created_features.append(feature_obj.name)

        # 2. Assign full permissions to Admin role
        RoleFeaturePermission.objects.get_or_create(
            role=admin_role,
            feature=feature_obj,
            defaults={
                "can_view": True,
                "can_add": True,
                "can_edit": True,
                "can_delete": True,
            }
        )

    return created_features

