"""The public showroom - no sign-in. Only listed cars for sale; never staff data, cost or the full VIN."""
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from shared.pagination import paginated_response
from shared.responses import ok

from .. import checklist, vocabulary
from ..services import inspections, reference, search
from . import serializers as s


class PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class OptionsView(PublicView):
    """Everything the "add a car" form and the search filters need, in Arabic and English."""

    @extend_schema(responses={200: dict})
    def get(self, request):
        options = {name: vocabulary.labelled(values) for name, values in vocabulary.OPTIONS.items()}
        return ok({**options, "doctor_check": checklist.as_options(), "doctor_check_items": checklist.ITEM_COUNT})


class MakeListView(PublicView):
    @extend_schema(responses=s.MakeSerializer(many=True))
    def get(self, request):
        return ok(s.MakeSerializer(reference.makes(), many=True).data)


class ModelListView(PublicView):
    @extend_schema(responses=s.CarModelSerializer(many=True))
    def get(self, request, make_id: int):
        return ok(s.CarModelSerializer(reference.models_of(make_id=make_id), many=True).data)


class FeatureListView(PublicView):
    @extend_schema(responses=s.FeatureSerializer(many=True))
    def get(self, request):
        return ok(s.FeatureSerializer(reference.features(), many=True).data)


class ShowroomView(PublicView):
    @extend_schema(parameters=[s.ShowroomFilterSerializer], responses=s.VehicleCardSerializer(many=True))
    def get(self, request):
        query = request.query_params.copy()
        filters = s.ShowroomFilterSerializer(data={**query.dict(), "features": query.getlist("features")})
        filters.is_valid(raise_exception=True)
        return paginated_response(self, request, search.showroom(**filters.validated_data), s.VehicleCardSerializer)


class FacetsView(PublicView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        return ok(search.facets())


class PublicVehicleView(PublicView):
    @extend_schema(responses=s.VehiclePublicSerializer)
    def get(self, request, vehicle_id: int):
        return ok(s.VehiclePublicSerializer(search.public_vehicle(vehicle_id=vehicle_id)).data)


class PublicVehicleReportView(PublicView):
    """The latest Doctor Check of a listed car."""

    @extend_schema(responses=s.PublicReportSerializer)
    def get(self, request, vehicle_id: int):
        search.public_vehicle(vehicle_id=vehicle_id)  # 404 unless the car is listed
        report = inspections.latest_completed(vehicle_id=vehicle_id)
        return ok(s.PublicReportSerializer(report).data if report else None)


class VerifyReportView(PublicView):
    """Scan the QR on a printed report: is it genuine?"""

    @extend_schema(responses=s.PublicReportSerializer)
    def get(self, request, code: str):
        return ok(s.PublicReportSerializer(inspections.verify(code=code)).data)
