"""The Doctor Check, from the inspector's tablet."""
from drf_spectacular.utils import extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.views import APIView

from shared.context import get_context
from shared.responses import created, ok

from ..services import inspections
from . import serializers as s
from .permissions import Inspects, IsStaff


class VehicleInspectionsView(APIView):
    def get_permissions(self):
        return [Inspects()] if self.request.method == "POST" else [IsStaff()]

    @extend_schema(responses=s.ReportSerializer(many=True))
    def get(self, request, vehicle_id: int):
        return ok(s.ReportSerializer(inspections.for_vehicle(vehicle_id=vehicle_id), many=True).data)

    @extend_schema(request=s.InspectionStartSerializer, responses=s.ReportSerializer)
    def post(self, request, vehicle_id: int):
        data = s.InspectionStartSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        report = inspections.start(actor=get_context(request), vehicle_id=vehicle_id, **data.validated_data)
        return created(s.ReportSerializer(report).data)


class InspectionDetailView(APIView):
    permission_classes = [IsStaff]

    @extend_schema(responses=s.ReportSerializer)
    def get(self, request, report_id: int):
        return ok(s.ReportSerializer(inspections.get(report_id=report_id)).data)


class InspectionItemsView(APIView):
    permission_classes = [Inspects]

    @extend_schema(request=s.RecordItemsSerializer, responses=s.ReportSerializer)
    def put(self, request, report_id: int):
        data = s.RecordItemsSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        inspections.record(actor=get_context(request), report_id=report_id, **data.validated_data)
        return ok(s.ReportSerializer(inspections.get(report_id=report_id)).data)


class InspectionItemPhotoView(APIView):
    permission_classes = [Inspects]
    parser_classes = [MultiPartParser]

    @extend_schema(request=s.ItemPhotoSerializer, responses=s.CheckItemSerializer)
    def post(self, request, report_id: int):
        data = s.ItemPhotoSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        item = inspections.add_item_photo(actor=get_context(request), report_id=report_id,
                                          code=data.validated_data["code"], upload=data.validated_data["image"])
        return ok(s.CheckItemSerializer(item).data)


class InspectionCompleteView(APIView):
    permission_classes = [Inspects]

    @extend_schema(request=s.CompleteInspectionSerializer, responses=s.ReportSerializer)
    def post(self, request, report_id: int):
        data = s.CompleteInspectionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        report = inspections.complete(actor=get_context(request), report_id=report_id, **data.validated_data)
        return ok(s.ReportSerializer(inspections.get(report_id=report.id)).data)
