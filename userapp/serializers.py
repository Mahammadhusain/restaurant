from rest_framework import serializers
from .models import *
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken


# ================================================================
# ==== User Management Serializers ====
# ================================================================
class UserReadSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    role_name = serializers.CharField(source="role.name", read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "role",
            "role_name",
            "is_active",
            "is_staff",
            "is_superuser",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "is_superuser",
            "created_at",
            "updated_at",
        )

    def get_full_name(self, obj):
        return obj.full_name


class UserCreateUpdateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = (
            "email",
            "first_name",
            "last_name",
            "phone",
            "role",
            "is_active",
            "is_staff",
            "password",
        )

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)

        instance.save()
        return instance



class FeaturePermissionSerializer(serializers.ModelSerializer):
    feature_code = serializers.CharField(source="feature.code")
    feature_name = serializers.CharField(source="feature.name")

    class Meta:
        model = RoleFeaturePermission
        fields = [
            "feature_code",
            "feature_name",
            "can_view",
            "can_add",
            "can_edit",
            "can_delete",
        ]


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs.get("email")
        password = attrs.get("password")

        user = authenticate(email=email, password=password)

        if not user:
            raise serializers.ValidationError("Invalid email or password")

        if not user.is_active:
            raise serializers.ValidationError("User account is disabled")

        refresh = RefreshToken.for_user(user)

        # =====================================================
        # 🔐 PERMISSIONS (USER > ROLE)
        # =====================================================
        permissions_map = {}

        # 1️⃣ USER-LEVEL PERMISSIONS (override)
        user_perms = RoleFeaturePermission.objects.select_related("feature").filter(
            user=user,
            is_active=True
        )

        for perm in user_perms:
            permissions_map[perm.feature.code] = perm

        # 2️⃣ ROLE-LEVEL PERMISSIONS (fallback)
        if user.role:
            role_perms = RoleFeaturePermission.objects.select_related("feature").filter(
                role=user.role,
                is_active=True,
                feature__is_active=True,
            )

            for perm in role_perms:
                # only add if user override does not exist
                if perm.feature.code not in permissions_map:
                    permissions_map[perm.feature.code] = perm

        # 3️⃣ SERIALIZE FINAL PERMISSIONS
        permissions = FeaturePermissionSerializer(
            permissions_map.values(),
            many=True
        ).data

        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {
                "id": user.id,
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role.name if user.role else None,
            },
            "permissions": permissions,
        }

    

class AssignRolePermissionSerializer(serializers.Serializer):
    role_id = serializers.IntegerField()
    feature_id = serializers.IntegerField()
    can_view = serializers.BooleanField(default=False)
    can_add = serializers.BooleanField(default=False)
    can_edit = serializers.BooleanField(default=False)
    can_delete = serializers.BooleanField(default=False)

    def validate(self, attrs):
        try:
            attrs["role"] = Role.objects.get(id=attrs["role_id"])
        except Role.DoesNotExist:
            raise serializers.ValidationError("Role not found")

        try:
            attrs["feature"] = Feature.objects.get(id=attrs["feature_id"])
        except Feature.DoesNotExist:
            raise serializers.ValidationError("Feature not found")

        return attrs

# Assign Permissions For User
class PermissionFlagsSerializer(serializers.Serializer):
    can_view = serializers.BooleanField(default=False)
    can_add = serializers.BooleanField(default=False)
    can_edit = serializers.BooleanField(default=False)
    can_delete = serializers.BooleanField(default=False)

class FeaturePermissionItemSerializer(serializers.Serializer):
    feature_id = serializers.IntegerField()
    permissions = PermissionFlagsSerializer()

    def validate_feature_id(self, value):
        if not Feature.objects.filter(id=value).exists():
            raise serializers.ValidationError("Feature not found")
        return value

class AssignUserPermissionPayloadSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=True)
    status = serializers.BooleanField(required=False)
    data = FeaturePermissionItemSerializer(many=True, required=True)

    def validate_user_id(self, value):
        try:
            return User.objects.get(id=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("User not found")

    def validate_data(self, value):
        feature_ids = [item["feature_id"] for item in value]
        if len(feature_ids) != len(set(feature_ids)):
            raise serializers.ValidationError("Duplicate feature_id found")
        return value
    
# Role Feature Permissions Serializer
class RoleFeaturePermissionItemSerializer(serializers.Serializer):
    feature_id = serializers.IntegerField()
    permissions = PermissionFlagsSerializer()

    def validate_feature_id(self, value):
        if not Feature.objects.filter(id=value).exists():
            raise serializers.ValidationError("Feature not found")
        return value

class AssignRolePermissionPayloadSerializer(serializers.Serializer):
    role_id = serializers.IntegerField(required=True)
    status = serializers.BooleanField(required=False)
    data = RoleFeaturePermissionItemSerializer(many=True, required=True)

    def validate_role_id(self, value):
        try:
            return Role.objects.get(id=value)
        except Role.DoesNotExist:
            raise serializers.ValidationError("Role not found")

    def validate_data(self, value):
        feature_ids = [item["feature_id"] for item in value]
        if len(feature_ids) != len(set(feature_ids)):
            raise serializers.ValidationError("Duplicate feature_id found")
        return value



# Feature-wise Permission List Serializer
class FeatureWisePermissionSerializer(serializers.Serializer):
    feature_id = serializers.IntegerField()
    feature_name = serializers.CharField()
    feature_code = serializers.CharField()
    permissions = serializers.DictField()