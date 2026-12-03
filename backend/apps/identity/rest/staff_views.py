"""Staff management - the system admin only. No endpoint here reads or changes anyone's credentials,
sessions, sign-in history, two-step settings or personal profile."""
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.responses import created, no_content, ok

from ..services import staff
from . import serializers as s
from .permissions import IsSystemAdmin


class StaffListView(APIView):
    permission_classes = [IsSystemAdmin]

    @extend_schema(parameters=[s.StaffFilterSerializer], responses=s.StaffSerializer(many=True))
    def get(self, request):
        filters = s.StaffFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return paginated_response(self, request, staff.staff_list(**filters.validated_data), s.StaffSerializer)

    @extend_schema(request=s.StaffInviteSerializer, responses=s.StaffSerializer)
    def post(self, request):
        data = s.StaffInviteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        assignment = staff.invite(actor_id=get_context(request).user_id, **data.validated_data)
        return created(s.StaffSerializer(assignment).data)


class StaffDetailView(APIView):
    permission_classes = [IsSystemAdmin]

    @extend_schema(request=s.StaffChangeSerializer, responses=s.StaffSerializer)
    def patch(self, request, user_id: int):
        data = s.StaffChangeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        assignment = staff.change(actor_id=get_context(request).user_id, user_id=user_id, **data.validated_data)
        return ok(s.StaffSerializer(assignment).data)

    @extend_schema(responses={204: None})
    def delete(self, request, user_id: int):
        staff.remove(actor_id=get_context(request).user_id, user_id=user_id)
        return no_content()


class AccountSuspendView(APIView):
    permission_classes = [IsSystemAdmin]
    active = False

    @extend_schema(request=None, responses=s.AccountStatusSerializer)
    def post(self, request, user_id: int):
        user = staff.set_active(actor_id=get_context(request).user_id, user_id=user_id, active=self.active)
        return ok({"user_id": user.id, "is_active": user.is_active})


class AccountRestoreView(AccountSuspendView):
    active = True
