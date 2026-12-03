from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.responses import ok

from ..services import delivery
from .serializers import (
    CountSerializer,
    InboxFilterSerializer,
    NotificationSerializer,
    PreferenceSerializer,
    PreferenceUpdateSerializer,
)


class InboxView(APIView):
    @extend_schema(parameters=[InboxFilterSerializer], responses=NotificationSerializer(many=True))
    def get(self, request):
        filters = InboxFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = delivery.inbox(user_id=get_context(request).user_id, **filters.validated_data)
        return paginated_response(self, request, rows, NotificationSerializer)


class UnreadCountView(APIView):
    @extend_schema(responses=CountSerializer)
    def get(self, request):
        return ok({"unread": delivery.unread_count(user_id=get_context(request).user_id)})


class ReadView(APIView):
    @extend_schema(request=None, responses=NotificationSerializer)
    def post(self, request, notification_id: int):
        note = delivery.mark_read(user_id=get_context(request).user_id, notification_id=notification_id)
        return ok(NotificationSerializer(note).data)


class ReadAllView(APIView):
    @extend_schema(request=None, responses=CountSerializer)
    def post(self, request):
        return ok({"unread": 0, "marked": delivery.mark_all_read(user_id=get_context(request).user_id)})


class PreferenceView(APIView):
    @extend_schema(responses=PreferenceSerializer)
    def get(self, request):
        return ok(PreferenceSerializer(delivery.preference(user_id=get_context(request).user_id)).data)

    @extend_schema(request=PreferenceUpdateSerializer, responses=PreferenceSerializer)
    def patch(self, request):
        data = PreferenceUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        pref = delivery.set_preference(user_id=get_context(request).user_id, **data.validated_data)
        return ok(PreferenceSerializer(pref).data)
