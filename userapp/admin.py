# accounts/admin.py
from django.contrib import admin
from helper.utils import BaseAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Role, Feature, RoleFeaturePermission


# -------------------
# Role & Feature
# -------------------
@admin.register(Role)
class RoleAdmin(BaseAdmin):
    list_display = ('name', 'description', 'created_at', 'updated_at', 'is_active')
    search_fields = ('name',)


@admin.register(Feature)
class FeatureAdmin(BaseAdmin):
    list_display = ('name', 'code', 'description', 'created_at', 'updated_at', 'is_active')
    search_fields = ('name', 'code')


# -------------------
# RoleFeaturePermission
# -------------------
@admin.register(RoleFeaturePermission)
class RoleFeaturePermissionAdmin(BaseAdmin):
    list_display = ('role','user','feature', 'can_view', 'can_add', 'can_edit', 'can_delete', 'created_at')
    list_filter = ('role', 'feature', 'can_view', 'can_add', 'can_edit', 'can_delete')
    search_fields = ('role__name', 'feature__name')


# -------------------
# Custom User
# -------------------
@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('email', 'first_name','last_name', 'role', 'is_staff', 'is_superuser', 'is_active', 'created_at', 'updated_at')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'role')
    search_fields = ('email', 'first_name','last_name', 'phone')
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('email',)

    # Fields for add/edit forms
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal Info', {'fields': ('first_name','last_name', 'phone', 'role')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login','created_at', 'updated_at')}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name','last_name', 'phone', 'role', 'password1', 'password2', 'is_staff', 'is_superuser'),
        }),
    )
