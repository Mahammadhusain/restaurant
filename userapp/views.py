from .serializers import *
from django.db.models import Q
from .filters import UserFilter
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter
from helper.utils import BaseAPIView
from django.db import transaction
from .serializers import *
from rest_framework.views import APIView
from rest_framework.response import Response
from helper.utils import BaseModelViewSet
from rest_framework import status


class UserViewSet(BaseModelViewSet):
    """
    User Management APIs (RBAC Protected)
    """

    queryset = User.all_objects.select_related("role")
    serializer_class = UserReadSerializer
    feature_name = "usr"

    # 🔍 Filtering & Ordering
    filter_backends = [
        DjangoFilterBackend,
        OrderingFilter,
    ]
    filterset_class = UserFilter
    ordering = ["-created_at"]

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return UserCreateUpdateSerializer
        return UserReadSerializer

    # 🔁 Soft delete
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_active = False
        instance.save(update_fields=["is_active"])

        return self.success(
            "User deactivated successfully.",
            None
        )


class LoginAPIView(BaseAPIView):
    authentication_classes = []  # 🔓 Public
    permission_classes = []      # 🔓 Public

    public_methods = ["post"]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return Response({
            "status": True,
            "message": "Login successful",
            "data": serializer.validated_data
        }, status=status.HTTP_200_OK)

# Assign Permissions for Role
class AssignRolePermissionAPIView(APIView):
    """
    Assign / Update permissions for a ROLE (bulk, feature-wise)
    """
    feature_name = "assign_role_permission"

    def post(self, request):
        serializer = AssignRolePermissionPayloadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        role = serializer.validated_data["role_id"]
        feature_data = serializer.validated_data["data"]

        assigned = []

        with transaction.atomic():
            for item in feature_data:
                feature = Feature.objects.get(id=item["feature_id"])
                perms = item["permissions"]

                perm_obj, _ = RoleFeaturePermission.objects.update_or_create(
                    role=role,
                    feature=feature,
                    defaults={
                        "user": None,  # IMPORTANT: role-level permission
                        "can_view": perms.get("can_view", False),
                        "can_add": perms.get("can_add", False),
                        "can_edit": perms.get("can_edit", False),
                        "can_delete": perms.get("can_delete", False),
                    }
                )

                assigned.append({
                    "feature_id": feature.id,
                    "feature_name": feature.name,
                    "feature_code": feature.code,
                    "permissions": {
                        "can_view": perm_obj.can_view,
                        "can_add": perm_obj.can_add,
                        "can_edit": perm_obj.can_edit,
                        "can_delete": perm_obj.can_delete,
                    }
                })

        return Response({
            "status": True,
            "message": "Role permissions assigned successfully",
            "data": assigned
        }, status=status.HTTP_200_OK)
    
# Assign Permissions for User
class AssignUserPermissionAPIView(APIView):
    """
    Assign / Update permissions for a USER (feature-wise payload + user_id)
    """
    feature_name = "assign_user_permission"

    def post(self, request):
        serializer = AssignUserPermissionPayloadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user_id"]
        feature_data = serializer.validated_data["data"]

        assigned = []

        with transaction.atomic():
            for item in feature_data:
                feature = Feature.objects.get(id=item["feature_id"])
                perms = item["permissions"]

                perm_obj, _ = RoleFeaturePermission.objects.update_or_create(
                    user=user,
                    feature=feature,
                    defaults={
                        "role": None,
                        "can_view": perms.get("can_view", False),
                        "can_add": perms.get("can_add", False),
                        "can_edit": perms.get("can_edit", False),
                        "can_delete": perms.get("can_delete", False),
                    }
                )

                assigned.append({
                    "feature_id": feature.id,
                    "feature_name": feature.name,
                    "feature_code": feature.code,
                    "permissions": {
                        "can_view": perm_obj.can_view,
                        "can_add": perm_obj.can_add,
                        "can_edit": perm_obj.can_edit,
                        "can_delete": perm_obj.can_delete,
                    }
                })

        return Response({
            "status": True,
            "message": "User permissions assigned successfully",
            "data": assigned
        }, status=status.HTTP_200_OK)
    

# Feature wise permissions list
class FeatureWisePermissionListAPIView(APIView):
    """
    List all permissions grouped by feature
    """

    def get(self, request):
        permissions = (
            RoleFeaturePermission.objects
            .select_related("feature")
        )

        feature_map = {}

        for perm in permissions:
            feature = perm.feature

            feature_map[feature.id] = {
                "feature_id": feature.id,
                "feature_name": feature.name,
                "feature_code": feature.code,
                "permissions": {
                    "can_view": perm.can_view,
                    "can_add": perm.can_add,
                    "can_edit": perm.can_edit,
                    "can_delete": perm.can_delete,
                }
            }

        serializer = FeatureWisePermissionSerializer(
            feature_map.values(), many=True
        )

        return Response({
            "status": True,
            "data": serializer.data
        }, status=status.HTTP_200_OK)