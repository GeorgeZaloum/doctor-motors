from drf_spectacular.utils import extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.permissions import roles
from shared.responses import created, ok
from shared.roles import Role
from shared.throttling import AuthRateThrottle, client_address

from ..services import offers, purchase, requests, valuation
from . import serializers as s

SalesTeam = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.SALES_AGENT)
SalesManagers = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER)


class EstimateView(APIView):
    """The website's "what is my car worth?" - no sign-in, throttled per address."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    @extend_schema(request=s.EstimateRequestSerializer, responses=s.EstimateSerializer)
    def post(self, request):
        data = s.EstimateRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return ok(s.EstimateSerializer(valuation.estimate_for(**data.validated_data)).data)


class MyRequestListView(APIView):
    @extend_schema(responses=s.SellRequestSerializer(many=True))
    def get(self, request):
        rows = requests.mine(customer_user_id=get_context(request).user_id)
        return paginated_response(self, request, rows, s.SellRequestSerializer)

    @extend_schema(request=s.SubmitSerializer, responses=s.SellRequestSerializer)
    def post(self, request):
        data = s.SubmitSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        found = requests.submit(customer_user_id=get_context(request).user_id, **data.validated_data)
        return created(s.SellRequestSerializer(found).data)


class MyRequestDetailView(APIView):
    @extend_schema(responses=s.SellRequestSerializer)
    def get(self, request, request_id: int):
        return ok(s.SellRequestSerializer(requests.own(customer_user_id=get_context(request).user_id,
                                                       request_id=request_id)).data)


class MyRequestPhotoView(APIView):
    parser_classes = [MultiPartParser]

    @extend_schema(request=s.CarPhotoUploadSerializer, responses={201: None})
    def post(self, request, request_id: int):
        data = s.CarPhotoUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        photo = requests.add_photo(customer_user_id=get_context(request).user_id, request_id=request_id,
                                   upload=data.validated_data["image"])
        return created({"url": photo.image.url})


class MyRequestCancelView(APIView):
    @extend_schema(request=None, responses=s.SellRequestSerializer)
    def post(self, request, request_id: int):
        found = requests.cancel(customer_user_id=get_context(request).user_id, request_id=request_id)
        return ok(s.SellRequestSerializer(found).data)


class MyOfferAnswerView(APIView):
    @extend_schema(request=s.AnswerSerializer, responses=s.OfferSerializer)
    def post(self, request, request_id: int):
        data = s.AnswerSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        offer = offers.answer(customer_user_id=get_context(request).user_id, request_id=request_id,
                              ip=client_address(request), **data.validated_data)
        return ok(s.OfferSerializer(offer).data)


class MyCreditsView(APIView):
    @extend_schema(responses=s.CreditSerializer(many=True))
    def get(self, request):
        return ok(s.CreditSerializer(purchase.available_credits(customer_user_id=get_context(request).user_id),
                                     many=True).data)


class StaffRequestListView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(parameters=[s.StaffFilterSerializer], responses=s.StaffSellRequestSerializer(many=True))
    def get(self, request):
        filters = s.StaffFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = requests.staff_list(actor=get_context(request), **filters.validated_data)
        return paginated_response(self, request, rows, s.StaffSellRequestSerializer)


class StaffRequestDetailView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(responses=s.StaffSellRequestSerializer)
    def get(self, request, request_id: int):
        return ok(s.StaffSellRequestSerializer(requests.staff_get(actor=get_context(request),
                                                                  request_id=request_id)).data)


class ScheduleView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=s.ScheduleSerializer, responses=s.StaffSellRequestSerializer)
    def post(self, request, request_id: int):
        data = s.ScheduleSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        found = requests.schedule(actor=get_context(request), request_id=request_id, **data.validated_data)
        return ok(s.StaffSellRequestSerializer(found).data)


class AppraiseView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=s.AppraiseSerializer, responses=s.AppraisalSerializer)
    def post(self, request, request_id: int):
        data = s.AppraiseSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        appraisal = requests.appraise(actor=get_context(request), request_id=request_id, **data.validated_data)
        return ok(s.AppraisalSerializer(appraisal).data)


class MakeOfferView(APIView):
    permission_classes = [SalesManagers]

    @extend_schema(request=s.MakeOfferSerializer, responses=s.OfferSerializer)
    def post(self, request, request_id: int):
        data = s.MakeOfferSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        offer = offers.make(actor=get_context(request), request_id=request_id, **data.validated_data)
        return created(s.OfferSerializer(offer).data)


class CompletePurchaseView(APIView):
    permission_classes = [SalesManagers]

    @extend_schema(request=s.CompleteSerializer, responses=s.StaffSellRequestSerializer)
    def post(self, request, request_id: int):
        data = s.CompleteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        found = purchase.complete(actor=get_context(request), request_id=request_id, **data.validated_data)
        return ok(s.StaffSellRequestSerializer(found).data)


class ValuationBaseView(APIView):
    permission_classes = [SalesManagers]

    @extend_schema(responses=s.BaseSerializer(many=True))
    def get(self, request):
        return paginated_response(self, request, valuation.bases(), s.BaseSerializer)

    @extend_schema(request=s.BaseWriteSerializer, responses=s.BaseSerializer)
    def post(self, request):
        data = s.BaseWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        base = valuation.set_base(actor_id=get_context(request).user_id, **data.validated_data)
        return created(s.BaseSerializer(base).data)
