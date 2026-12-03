from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.views import APIView

from shared.context import get_context
from shared.permissions import roles
from shared.responses import ok
from shared.roles import Role

from ..services import dashboard


class PeriodSerializer(serializers.Serializer):
    since = serializers.DateField(required=False)
    until = serializers.DateField(required=False)
    branch_id = serializers.IntegerField(min_value=1, required=False)


class DashboardView(APIView):
    permission_classes = [roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER, Role.ACCOUNTANT)]

    @extend_schema(parameters=[PeriodSerializer], responses={200: dict})
    def get(self, request):
        filters = PeriodSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return ok(dashboard.build(actor=get_context(request), **filters.validated_data))
