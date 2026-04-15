from django.contrib.auth.models import *
from django.db import models
from helperapp.models import BaseModel

class Role(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Feature(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=50, unique=True)  # e.g., "can_view_kot"
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name



class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150, blank=True, null=True)
    last_name = models.CharField(max_length=150, blank=True, null=True)
    # full_name = models.CharField(max_length=150, blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, related_name="users")
    is_staff = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()

    def has_feature_permission(self, feature_code, action="view"):
        VALID_ACTIONS = {"view", "add", "edit", "delete"}
        if action not in VALID_ACTIONS:
            return False

        try:
            feature = Feature.objects.get(code=feature_code)
        except Feature.DoesNotExist:
            return False

        # 1️⃣ USER-LEVEL PERMISSION (override only if TRUE)
        user_perm = RoleFeaturePermission.objects.filter(
            user=self,
            role__isnull=True,
            feature=feature
        ).first()

        if user_perm:
            value = getattr(user_perm, f"can_{action}")
            if value:  
                # only override if TRUE
                return True
            # otherwise fall back to role permissions

        # 2️⃣ ROLE-LEVEL PERMISSION
        if self.role:
            role_perm = RoleFeaturePermission.objects.filter(
                role=self.role,
                user__isnull=True,
                feature=feature
            ).first()

            if role_perm:
                return getattr(role_perm, f"can_{action}")

        return False




    def __str__(self):
        return self.full_name


    @property
    def full_name(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name if name else self.email

class RoleFeaturePermission(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE,db_index=True, related_name="role_permissions", blank=True, null=True)
    role = models.ForeignKey(Role, on_delete=models.CASCADE,db_index=True, related_name="permissions", blank=True, null=True)
    feature = models.ForeignKey(Feature, on_delete=models.CASCADE,db_index=True, related_name="role_permissions")
    can_view = models.BooleanField(default=False)
    can_add = models.BooleanField(default=False)
    can_edit = models.BooleanField(default=False)
    can_delete = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "feature"],
                name="unique_user_feature_permission"
            ),
            models.UniqueConstraint(
                fields=["role", "feature"],
                name="unique_role_feature_permission"
            ),
        ]