"""Stock management for staff: cars, photos, transfers, reference data, aging report."""
from django.http import HttpResponse
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.responses import created, no_content, ok

from ..services import access, aging, importing, photos, reference, transfers, vehicles
from . import serializers as s
from .permissions import IsStaff, ManagesFleet, SeesStockReports


def _vehicle(request, vehicle) -> dict:
    hide = access.hidden_price_fields(get_context(request).role)
    return s.VehicleStaffSerializer(vehicle, hide=hide).data


class StaffVehicleListView(APIView):
    def get_permissions(self):
        return [ManagesFleet()] if self.request.method == "POST" else [IsStaff()]

    @extend_schema(parameters=[s.StaffVehicleFilterSerializer], responses=s.VehicleCardSerializer(many=True))
    def get(self, request):
        filters = s.StaffVehicleFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return paginated_response(self, request, vehicles.staff_listing(**filters.validated_data),
                                  s.VehicleCardSerializer)

    @extend_schema(request=s.VehicleWriteSerializer, responses=s.VehicleStaffSerializer)
    def post(self, request):
        data = s.VehicleWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        vehicle = vehicles.create(actor=get_context(request), **data.validated_data)
        return created(_vehicle(request, vehicles.get(vehicle_id=vehicle.id)))


class StaffVehicleDetailView(APIView):
    def get_permissions(self):
        return [IsStaff()] if self.request.method == "GET" else [ManagesFleet()]

    @extend_schema(responses=s.VehicleStaffSerializer)
    def get(self, request, vehicle_id: int):
        return ok(_vehicle(request, vehicles.get(vehicle_id=vehicle_id)))

    @extend_schema(request=s.VehicleUpdateSerializer, responses=s.VehicleStaffSerializer)
    def patch(self, request, vehicle_id: int):
        data = s.VehicleUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        vehicles.update(actor=get_context(request), vehicle_id=vehicle_id, **data.validated_data)
        return ok(_vehicle(request, vehicles.get(vehicle_id=vehicle_id)))


class VehicleMoveView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(request=s.MoveSerializer, responses=s.VehicleStaffSerializer)
    def post(self, request, vehicle_id: int):
        data = s.MoveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        vehicles.move(actor=get_context(request), vehicle_id=vehicle_id, **data.validated_data)
        return ok(_vehicle(request, vehicles.get(vehicle_id=vehicle_id)))


class VehicleHistoryView(APIView):
    permission_classes = [IsStaff]

    @extend_schema(responses=s.HistorySerializer)
    def get(self, request, vehicle_id: int):
        statuses, prices = vehicles.history(vehicle_id=vehicle_id)
        return ok(s.HistorySerializer({"statuses": statuses, "prices": prices}).data)


class PhotoListView(APIView):
    permission_classes = [ManagesFleet]
    parser_classes = [MultiPartParser]

    @extend_schema(request=s.PhotoUploadSerializer, responses=s.PhotoSerializer)
    def post(self, request, vehicle_id: int):
        data = s.PhotoUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        photo = photos.add(actor=get_context(request), vehicle_id=vehicle_id, upload=data.validated_data["image"],
                           caption=data.validated_data["caption"], is_cover=data.validated_data["is_cover"])
        return created(s.PhotoSerializer(photo).data)


class PhotoOrderView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(request=s.PhotoOrderSerializer, responses={204: None})
    def put(self, request, vehicle_id: int):
        data = s.PhotoOrderSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        photos.reorder(actor=get_context(request), vehicle_id=vehicle_id, **data.validated_data)
        return no_content()


class PhotoCoverView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(request=None, responses=s.PhotoSerializer)
    def post(self, request, vehicle_id: int, photo_id: int):
        """Make this photo the cover."""
        return ok(s.PhotoSerializer(photos.make_cover(actor=get_context(request), vehicle_id=vehicle_id,
                                                      photo_id=photo_id)).data)


class PhotoDetailView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(responses={204: None})
    def delete(self, request, vehicle_id: int, photo_id: int):
        photos.remove(actor=get_context(request), vehicle_id=vehicle_id, photo_id=photo_id)
        return no_content()


class TransferListView(APIView):
    def get_permissions(self):
        return [ManagesFleet()] if self.request.method == "POST" else [IsStaff()]

    @extend_schema(parameters=[s.TransferFilterSerializer], responses=s.TransferSerializer(many=True))
    def get(self, request):
        filters = s.TransferFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return paginated_response(self, request, transfers.listing(**filters.validated_data), s.TransferSerializer)

    @extend_schema(request=s.TransferStartSerializer, responses=s.TransferSerializer)
    def post(self, request):
        data = s.TransferStartSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.TransferSerializer(transfers.start(actor=get_context(request), **data.validated_data)).data)


class TransferCompleteView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(request=None, responses=s.TransferSerializer)
    def post(self, request, transfer_id: int):
        return ok(s.TransferSerializer(transfers.complete(actor=get_context(request), transfer_id=transfer_id)).data)


class TransferCancelView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(request=None, responses=s.TransferSerializer)
    def post(self, request, transfer_id: int):
        return ok(s.TransferSerializer(transfers.cancel(actor=get_context(request), transfer_id=transfer_id)).data)


class AgingReportView(APIView):
    permission_classes = [SeesStockReports]

    @extend_schema(responses=s.AgingCarSerializer(many=True))
    def get(self, request):
        return ok(s.AgingCarSerializer(aging.report(branch_id=get_context(request).branch_id), many=True).data)


class MakeWriteView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(request=s.MakeWriteSerializer, responses=s.MakeSerializer)
    def post(self, request):
        data = s.MakeWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.MakeSerializer(reference.add_make(**data.validated_data)).data)


class ModelWriteView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(request=s.CarModelWriteSerializer, responses=s.CarModelSerializer)
    def post(self, request, make_id: int):
        data = s.CarModelWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.CarModelSerializer(reference.add_model(make_id=make_id, **data.validated_data)).data)


class FeatureWriteView(APIView):
    permission_classes = [ManagesFleet]

    @extend_schema(request=s.FeatureWriteSerializer, responses=s.FeatureSerializer)
    def post(self, request):
        data = s.FeatureWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.FeatureSerializer(reference.add_feature(**data.validated_data)).data)


class ImportView(APIView):
    """Bulk import from Excel / CSV / XML. `commit` false = preview (nothing is saved); true = import."""

    permission_classes = [ManagesFleet]
    parser_classes = [MultiPartParser]

    @extend_schema(request=s.ImportRequestSerializer, responses=s.ImportReportSerializer)
    def post(self, request):
        data = s.ImportRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        report = importing.run_import(actor=get_context(request), kind=data.validated_data["kind"],
                                      upload=data.validated_data["file"], commit=data.validated_data["commit"])
        return ok(s.ImportReportSerializer(report).data)


class ImportTemplateView(APIView):
    """A ready-to-fill template for an import, as Excel, CSV or XML."""

    permission_classes = [ManagesFleet]

    @extend_schema(parameters=[s.ImportTemplateRequestSerializer], responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    def get(self, request):
        query = s.ImportTemplateRequestSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        content, content_type, name = importing.template(kind=query.validated_data["kind"],
                                                         fmt=query.validated_data["file_type"])
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response
