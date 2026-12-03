from drf_spectacular.utils import extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from shared.context import get_context
from shared.permissions import roles
from shared.responses import no_content, ok
from shared.roles import Role

from ..services import showcase, slots
from . import serializers as s

MANAGEMENT = [roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER)]


class PublicShowcaseView(APIView):
    """The live home-page offers, in their places (at most six)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses=s.ShowcaseEntrySerializer(many=True))
    def get(self, request):
        return ok(s.ShowcaseEntrySerializer(showcase.public_showcase(), many=True).data)


class BoardView(APIView):
    """All six places with their state, for the management page."""

    permission_classes = MANAGEMENT

    @extend_schema(responses=s.BoardEntrySerializer(many=True))
    def get(self, request):
        slots.ensure_may_manage(get_context(request))
        return ok(s.BoardEntrySerializer(showcase.board(), many=True).data)


class SlotView(APIView):
    permission_classes = MANAGEMENT

    @extend_schema(request=s.SlotWriteSerializer, responses=s.SlotSerializer)
    def put(self, request, position: int):
        data = s.SlotWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        slot = slots.assign(actor=get_context(request), position=position, **data.validated_data)
        return ok(s.SlotSerializer(slot).data)

    @extend_schema(responses={204: None})
    def delete(self, request, position: int):
        slots.clear(actor=get_context(request), position=position)
        return no_content()


class SlotActiveView(APIView):
    permission_classes = MANAGEMENT

    @extend_schema(request=s.ActiveSerializer, responses=s.SlotSerializer)
    def patch(self, request, position: int):
        data = s.ActiveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        slot = slots.set_active(actor=get_context(request), position=position, **data.validated_data)
        return ok(s.SlotSerializer(slot).data)


class SlotImageView(APIView):
    permission_classes = MANAGEMENT
    parser_classes = [MultiPartParser]

    @extend_schema(request={"multipart/form-data": s.ImageSerializer}, responses=s.SlotSerializer)
    def put(self, request, position: int):
        data = s.ImageSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        slot = slots.set_image(actor=get_context(request), position=position, upload=data.validated_data["image"])
        return ok(s.SlotSerializer(slot).data)


class SwapView(APIView):
    permission_classes = MANAGEMENT

    @extend_schema(request=s.SwapSerializer, responses=s.SlotSerializer(many=True))
    def post(self, request):
        data = s.SwapSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        moved = slots.swap(actor=get_context(request), **data.validated_data)
        return ok(s.SlotSerializer(moved, many=True).data)
