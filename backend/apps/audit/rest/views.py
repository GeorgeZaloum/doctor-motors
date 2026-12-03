from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from shared.pagination import paginated_response
from shared.permissions import roles
from shared.roles import Role

from ..services import trail
from .serializers import AuditEntrySerializer, AuditFilterSerializer


class AuditTrailView(APIView):
    """The system admin's view of every staff write (no request bodies, no account security data)."""

    permission_classes = [roles(Role.SYSTEM_ADMIN)]

    @extend_schema(parameters=[AuditFilterSerializer], responses=AuditEntrySerializer(many=True))
    def get(self, request):
        filters = AuditFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return paginated_response(self, request, trail.entries(**filters.validated_data), AuditEntrySerializer)
