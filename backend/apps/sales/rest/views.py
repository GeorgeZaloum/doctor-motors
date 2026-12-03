from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.permissions import roles
from shared.responses import created, no_content, ok
from shared.roles import Role
from shared.throttling import AuthRateThrottle, client_address

from ..services import completion, contracts, deals, drives, leads, reservations, wishlist
from . import serializers as s

SalesTeam = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.SALES_AGENT)
SalesManagers = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER)


# ---- public & customer ----------------------------------------------------------------------------------
class PublicLeadView(APIView):
    """The website's contact / "I am interested" form. Throttled per address."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    @extend_schema(request=s.PublicLeadSerializer, responses={201: None})
    def post(self, request):
        data = s.PublicLeadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        leads.capture_from_website(**data.validated_data)
        return created(None)


class MyTestDriveListView(APIView):
    @extend_schema(responses=s.TestDriveSerializer(many=True))
    def get(self, request):
        return paginated_response(self, request, drives.mine(customer_user_id=get_context(request).user_id),
                                  s.TestDriveSerializer)

    @extend_schema(request=s.TestDriveRequestSerializer, responses=s.TestDriveSerializer)
    def post(self, request):
        data = s.TestDriveRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        drive = drives.request(customer_user_id=get_context(request).user_id, **data.validated_data)
        return created(s.TestDriveSerializer(drive).data)


class MyTestDriveCancelView(APIView):
    @extend_schema(request=None, responses=s.TestDriveSerializer)
    def post(self, request, drive_id: int):
        drive = drives.cancel_own(customer_user_id=get_context(request).user_id, drive_id=drive_id)
        return ok(s.TestDriveSerializer(drive).data)


class MyReservationListView(APIView):
    @extend_schema(responses=s.ReservationSerializer(many=True))
    def get(self, request):
        return paginated_response(self, request, reservations.mine(customer_user_id=get_context(request).user_id),
                                  s.ReservationSerializer)

    @extend_schema(request=s.ReserveSerializer, responses=s.ReservationSerializer)
    def post(self, request):
        data = s.ReserveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        found = reservations.reserve(customer_user_id=get_context(request).user_id, **data.validated_data)
        return created(s.ReservationSerializer(found).data)


class MyReservationCancelView(APIView):
    @extend_schema(request=None, responses=s.ReservationSerializer)
    def post(self, request, reservation_id: int):
        found = reservations.cancel_own(customer_user_id=get_context(request).user_id, reservation_id=reservation_id)
        return ok(s.ReservationSerializer(found).data)


class MyDealListView(APIView):
    @extend_schema(responses=s.CustomerDealSerializer(many=True))
    def get(self, request):
        return paginated_response(self, request, deals.mine(customer_user_id=get_context(request).user_id),
                                  s.CustomerDealSerializer)


class MyDealSignView(APIView):
    @extend_schema(request=s.SignSerializer, responses=s.CustomerDealSerializer)
    def post(self, request, deal_id: int):
        data = s.SignSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        deal = contracts.sign(customer_user_id=get_context(request).user_id, deal_id=deal_id,
                              ip=client_address(request), **data.validated_data)
        return ok(s.CustomerDealSerializer(deal).data)


class MyWishlistView(APIView):
    @extend_schema(responses=s.WishlistItemSerializer(many=True))
    def get(self, request):
        return ok(s.WishlistItemSerializer(wishlist.items(customer_user_id=get_context(request).user_id),
                                           many=True).data)

    @extend_schema(request=s.WishSerializer, responses=s.WishlistItemSerializer)
    def post(self, request):
        data = s.WishSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        item = wishlist.add(customer_user_id=get_context(request).user_id, **data.validated_data)
        return created(s.WishlistItemSerializer(item).data)


class MyWishlistItemView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, vehicle_id: int):
        wishlist.remove(customer_user_id=get_context(request).user_id, vehicle_id=vehicle_id)
        return no_content()


class MySavedSearchListView(APIView):
    @extend_schema(responses=s.SavedSearchSerializer(many=True))
    def get(self, request):
        return ok(s.SavedSearchSerializer(wishlist.searches(customer_user_id=get_context(request).user_id),
                                          many=True).data)

    @extend_schema(request=s.SavedSearchWriteSerializer, responses=s.SavedSearchSerializer)
    def post(self, request):
        data = s.SavedSearchWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        found = wishlist.save_search(customer_user_id=get_context(request).user_id, **data.validated_data)
        return created(s.SavedSearchSerializer(found).data)


class MySavedSearchDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, search_id: int):
        wishlist.delete_search(customer_user_id=get_context(request).user_id, search_id=search_id)
        return no_content()


# ---- staff ----------------------------------------------------------------------------------------------
class LeadListView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(parameters=[s.StatusFilterSerializer], responses=s.LeadSerializer(many=True))
    def get(self, request):
        filters = s.StatusFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return paginated_response(self, request, leads.listing(actor=get_context(request), **filters.validated_data),
                                  s.LeadSerializer)

    @extend_schema(request=s.StaffLeadSerializer, responses=s.LeadSerializer)
    def post(self, request):
        data = s.StaffLeadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        lead = leads.capture(assigned_user_id=get_context(request).user_id, **data.validated_data)
        return created(s.LeadSerializer(lead).data)


class LeadDetailView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=s.LeadUpdateSerializer, responses=s.LeadSerializer)
    def patch(self, request, lead_id: int):
        data = s.LeadUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        lead = leads.update(actor=get_context(request), lead_id=lead_id, **data.validated_data)
        return ok(s.LeadSerializer(lead).data)


class TestDriveListView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(parameters=[s.StatusFilterSerializer], responses=s.TestDriveSerializer(many=True))
    def get(self, request):
        rows = drives.listing(actor=get_context(request), status=request.query_params.get("status") or None)
        return paginated_response(self, request, rows, s.TestDriveSerializer)


class TestDriveMoveView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=s.TestDriveMoveSerializer, responses=s.TestDriveSerializer)
    def post(self, request, drive_id: int):
        data = s.TestDriveMoveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        drive = drives.move(actor=get_context(request), drive_id=drive_id, **data.validated_data)
        return ok(s.TestDriveSerializer(drive).data)


class ReservationListView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(parameters=[s.ReservationFilterSerializer], responses=s.ReservationSerializer(many=True))
    def get(self, request):
        filters = s.ReservationFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = reservations.listing(actor=get_context(request), **filters.validated_data)
        return paginated_response(self, request, rows, s.ReservationSerializer)


class DealListView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(parameters=[s.DealFilterSerializer], responses=s.StaffDealSerializer(many=True))
    def get(self, request):
        filters = s.DealFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return paginated_response(self, request, deals.listing(actor=get_context(request), **filters.validated_data),
                                  s.StaffDealSerializer)

    @extend_schema(request=s.OpenDealSerializer, responses=s.StaffDealSerializer)
    def post(self, request):
        data = s.OpenDealSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.StaffDealSerializer(deals.open_deal(actor=get_context(request),
                                                             **data.validated_data)).data)


class DealDetailView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(responses=s.StaffDealSerializer)
    def get(self, request, deal_id: int):
        return ok(s.StaffDealSerializer(deals.get(actor=get_context(request), deal_id=deal_id)).data)


class DealTermsView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=s.TermsSerializer, responses=s.TermsResultSerializer)
    def post(self, request, deal_id: int):
        data = s.TermsSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        deal, result = deals.set_terms(actor=get_context(request), deal_id=deal_id, **data.validated_data)
        return ok(s.TermsResultSerializer({"deal": deal, "quote": result}).data)


class DealApprovalRequestView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=None, responses=s.StaffDealSerializer)
    def post(self, request, deal_id: int):
        return ok(s.StaffDealSerializer(deals.request_approval(actor=get_context(request), deal_id=deal_id)).data)


class DealDecisionView(APIView):
    permission_classes = [SalesManagers]

    @extend_schema(request=s.DecisionSerializer, responses=s.StaffDealSerializer)
    def post(self, request, deal_id: int):
        data = s.DecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        deal = deals.decide(actor=get_context(request), deal_id=deal_id, **data.validated_data)
        return ok(s.StaffDealSerializer(deal).data)


class DealContractView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=None, responses=s.StaffDealSerializer)
    def post(self, request, deal_id: int):
        return ok(s.StaffDealSerializer(contracts.prepare(actor=get_context(request), deal_id=deal_id)).data)


class DealDeliverView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=s.DeliverSerializer, responses=s.StaffDealSerializer)
    def post(self, request, deal_id: int):
        data = s.DeliverSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        deal = completion.deliver(actor=get_context(request), deal_id=deal_id, **data.validated_data)
        return ok(s.StaffDealSerializer(deal).data)


class DealCancelView(APIView):
    permission_classes = [SalesTeam]

    @extend_schema(request=s.CancelSerializer, responses=s.StaffDealSerializer)
    def post(self, request, deal_id: int):
        data = s.CancelSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        deal = completion.cancel(actor=get_context(request), deal_id=deal_id, **data.validated_data)
        return ok(s.StaffDealSerializer(deal).data)
