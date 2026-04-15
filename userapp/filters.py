import django_filters
from django.db.models import Q, Value
from django.db.models.functions import Concat

from .models import User


class UserFilter(django_filters.FilterSet):
    """
    User filtering:
    - search: email OR full name (first + last)
    - ordering
    """

    search = django_filters.CharFilter(method="filter_search")

    ordering = django_filters.OrderingFilter(
        fields=(
            ("email", "email"),
            ("first_name", "first_name"),
            ("last_name", "last_name"),
            ("created_at", "created_at"),
            ("updated_at", "updated_at"),
        )
    )

    class Meta:
        model = User
        fields = [
            "role",
            "is_active",
            "is_staff",
        ]

    def filter_search(self, queryset, name, value):
        """
        Search by email or full name
        """

        queryset = queryset.annotate(
            full_name_search=Concat(
                "first_name",
                Value(" "),
                "last_name"
            )
        )

        return queryset.filter(
            Q(email__icontains=value) |
            Q(full_name_search__icontains=value)
        )
