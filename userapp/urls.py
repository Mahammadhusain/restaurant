from django.urls import path
from .views import *
from rest_framework.routers import DefaultRouter
from .views import UserViewSet

router = DefaultRouter()
router.register(r"users", UserViewSet, basename="users")

urlpatterns = [
    path("signin/", LoginAPIView.as_view(), name="signin"),
    path("permissions/assign-role/", AssignRolePermissionAPIView.as_view(), name="assign-role-permission"),
    path("permissions/assign-user/", AssignUserPermissionAPIView.as_view(), name="assign-user-permission"),
    path("features/permissions_list/",FeatureWisePermissionListAPIView.as_view(),name="feature-wise-permissions"),

]

urlpatterns += router.urls
