from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from shared.pagination import paginated_response
from shared.permissions import roles
from shared.responses import created, no_content, ok
from shared.roles import Role

from ..services import branches, hours
from .serializers import (
    BranchFilterSerializer,
    BranchSerializer,
    BranchUpdateSerializer,
    BranchWriteSerializer,
    HolidaySerializer,
    HolidayWriteSerializer,
    OpeningHoursSerializer,
    WeekSerializer,
)

ADMIN = [roles(Role.SYSTEM_ADMIN)]


class PublicBranchListView(APIView):
    """Open branches, with their opening hours (public website)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(parameters=[BranchFilterSerializer], responses=BranchSerializer(many=True))
    def get(self, request):
        filters = BranchFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return paginated_response(self, request, branches.listing(**filters.validated_data), BranchSerializer)


class PublicBranchDetailView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses=BranchSerializer)
    def get(self, request, branch_id: int):
        return ok(BranchSerializer(branches.get(branch_id=branch_id, include_inactive=False)).data)


class PublicHolidayListView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses=HolidaySerializer(many=True))
    def get(self, request, branch_id: int):
        return ok(HolidaySerializer(hours.holidays(branch_id=branch_id), many=True).data)


class ManageBranchListView(APIView):
    permission_classes = ADMIN

    @extend_schema(responses=BranchSerializer(many=True))
    def get(self, request):
        return paginated_response(self, request, branches.listing(include_inactive=True), BranchSerializer)

    @extend_schema(request=BranchWriteSerializer, responses=BranchSerializer)
    def post(self, request):
        data = BranchWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(BranchSerializer(branches.create(**data.validated_data)).data)


class ManageBranchDetailView(APIView):
    permission_classes = ADMIN

    @extend_schema(request=BranchUpdateSerializer, responses=BranchSerializer)
    def patch(self, request, branch_id: int):
        data = BranchUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        branches.update(branch_id=branch_id, **data.validated_data)
        return ok(BranchSerializer(branches.get(branch_id=branch_id)).data)


class ManageHoursView(APIView):
    permission_classes = ADMIN

    @extend_schema(request=WeekSerializer, responses=OpeningHoursSerializer(many=True))
    def put(self, request, branch_id: int):
        data = WeekSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        week = hours.set_week(branch_id=branch_id, days=data.validated_data["days"])
        return ok(OpeningHoursSerializer(week, many=True).data)


class ManageHolidayListView(APIView):
    permission_classes = ADMIN

    @extend_schema(request=HolidayWriteSerializer, responses=HolidaySerializer)
    def post(self, request):
        data = HolidayWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(HolidaySerializer(hours.add_holiday(**data.validated_data)).data)


class ManageHolidayDetailView(APIView):
    permission_classes = ADMIN

    @extend_schema(responses={204: None})
    def delete(self, request, holiday_id: int):
        hours.remove_holiday(holiday_id=holiday_id)
        return no_content()
