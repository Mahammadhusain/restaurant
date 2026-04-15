import django_filters
from .models import *


class LocationFilter(django_filters.FilterSet):
    min_capacity = django_filters.NumberFilter(
        field_name="capacity", lookup_expr="gte"
    )
    max_capacity = django_filters.NumberFilter(
        field_name="capacity", lookup_expr="lte"
    )

    class Meta:
        model = Location
        fields = [
            "location_type",
            "capacity",
        ]


class TableFilter(django_filters.FilterSet):
    min_seats = django_filters.NumberFilter(
        field_name="seats", lookup_expr="gte"
    )
    max_seats = django_filters.NumberFilter(
        field_name="seats", lookup_expr="lte"
    )

    class Meta:
        model = Table
        fields = [
            "location",
            "is_bookable",
            "seats",
        ]


class CustomerFilter(django_filters.FilterSet):
    min_loyalty_points = django_filters.NumberFilter(
        field_name="loyalty_points", lookup_expr="gte"
    )
    max_loyalty_points = django_filters.NumberFilter(
        field_name="loyalty_points", lookup_expr="lte"
    )

    class Meta:
        model = Customer
        fields = [
            "phone",
            "email",
            "loyalty_points",
        ]

class MenuItemFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(
        field_name="price", lookup_expr="gte"
    )
    max_price = django_filters.NumberFilter(
        field_name="price", lookup_expr="lte"
    )

    class Meta:
        model = MenuItem
        fields = [
            "category",
            "price",
        ]



