from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import *


router = DefaultRouter()
router.register(r'locations', LocationViewSet, basename='locations')
router.register(r'tables', TableViewSet, basename='tables')
router.register(r'customers', CustomerViewSet, basename='customers')
router.register(r'menu-categories', MenuCategoryViewSet, basename='menu-categories')
router.register(r'menu-items', MenuItemViewSet, basename='menu-items')
router.register(r'kots', KOTViewSet, basename='kots')
router.register(r'kot-lines', KOTLineViewSet, basename='kot-lines')
router.register(r'bill-books', BillBookViewSet, basename='bill-books')
router.register(r'invoices', InvoiceViewSet, basename='invoices')
router.register(r'invoice-lines', InvoiceLineViewSet, basename='invoice-lines')




urlpatterns = [
    path("restaurant/", RestaurantAPIView.as_view(), name="restaurant"),
    path("features/", FeatureListAPIView.as_view(), name="feature-list"),
    path("dropdown/<str:type>/",DropdownDataAPIView.as_view(),name="dropdown-data"),

    path('', include(router.urls)),

    path("add-kot/", AddKOTAPIView.as_view(), name="add-kot"),
    path("kot/update/", UpdateKOTDetailAPIView.as_view(), name="update-kot-detail"),
    # path("remove-kot/", RemoveKOTFromCacheAPIView.as_view(), name="remove-kot-from-cache"),
    path("location-wise-kot/<int:location_id>/", LocationWiseKOTAPIView.as_view(), name="location-wise-kot"),
    
    path("finalize-invoice/", FinalizeInvoiceAPIView.as_view(), name="finalize-invoice"),
    path("add-item/", AddItemToInvoiceAPIView.as_view(), name="add-item-invoice"),
    path("category-wise/menu-items/",MenuCategoryWiseItemsAPIView.as_view(),name="category-wise-menu-items"),
    path("get-session/<int:table_id>/", GetBillingSessionAPIView.as_view(), name="get-billing-session"),
    path("clear-session/<int:table_id>/", ClearBillingSessionAPIView.as_view(), name="clear-billing-session"),

    path("location/tables/", LocationWiseTableListAPIView.as_view(), name="location-wise-tables"),
    path("invoice/", InvoiceAPIView.as_view(), name="invoice-all"),
    path("invoice/<int:invoice_id>/", InvoiceAPIView.as_view(), name="invoice-detail"),
]





