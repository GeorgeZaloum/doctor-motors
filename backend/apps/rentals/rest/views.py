from drf_spectacular.utils import extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.permissions import roles
from shared.responses import created, ok
from shared.roles import Role

from ..services import bookings, browse, counter, driving, fleet, pricing
from . import serializers as s

RentalTeam = roles(Role.SYSTEM_ADMIN, Role.RENTAL_MANAGER, Role.RENTAL_AGENT)
RentalManagers = roles(Role.SYSTEM_ADMIN, Role.RENTAL_MANAGER)


class PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class FleetView(PublicView):
    """The bookable fleet with photos; with `since` and `until`, each car also says if it is free for that stay."""

    @extend_schema(parameters=[s.FleetFilterSerializer], responses=s.FleetCarSerializer(many=True))
    def get(self, request):
        filters = s.FleetFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return ok(s.FleetCarSerializer(browse.offers(**filters.validated_data), many=True).data)


class ExtrasView(PublicView):
    @extend_schema(responses=s.ExtraSerializer(many=True))
    def get(self, request):
        return ok(s.ExtraSerializer(fleet.extras(), many=True).data)


class CalendarView(PublicView):
    """Booked periods of a car - no names, only times."""

    @extend_schema(parameters=[s.CalendarRequestSerializer], responses=s.PeriodSerializer(many=True))
    def get(self, request, vehicle_id: int):
        window = s.CalendarRequestSerializer(data=request.query_params)
        window.is_valid(raise_exception=True)
        periods = bookings.calendar(vehicle_id=vehicle_id, **window.validated_data)
        return ok(s.PeriodSerializer([{"pickup_at": a, "return_at": b} for a, b in periods], many=True).data)


class QuoteView(APIView):
    @extend_schema(request=s.TripSerializer, responses=s.RentalQuoteSerializer)
    def post(self, request):
        data = s.TripSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = pricing.quote(customer_user_id=get_context(request).user_id, **data.validated_data)
        return ok(s.RentalQuoteSerializer(result).data)


class MyBookingListView(APIView):
    @extend_schema(responses=s.BookingSerializer(many=True))
    def get(self, request):
        return paginated_response(self, request, bookings.mine(customer_user_id=get_context(request).user_id),
                                  s.BookingSerializer)

    @extend_schema(request=s.TripSerializer, responses=s.BookingSerializer)
    def post(self, request):
        data = s.TripSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user_id = get_context(request).user_id
        booking = bookings.book(customer_user_id=user_id, created_by_user_id=user_id, **data.validated_data)
        return created(s.BookingSerializer(booking).data)


class MyBookingCancelView(APIView):
    @extend_schema(request=None, responses=s.BookingSerializer)
    def post(self, request, booking_id: int):
        booking = bookings.cancel_own(customer_user_id=get_context(request).user_id, booking_id=booking_id)
        return ok(s.BookingSerializer(booking).data)


class BookingListView(APIView):
    permission_classes = [RentalTeam]

    @extend_schema(parameters=[s.BookingFilterSerializer], responses=s.BookingSerializer(many=True))
    def get(self, request):
        filters = s.BookingFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = bookings.listing(actor=get_context(request), **filters.validated_data)
        return paginated_response(self, request, rows, s.BookingSerializer)

    @extend_schema(request=s.StaffTripSerializer, responses=s.BookingSerializer)
    def post(self, request):
        """Book at the counter for a customer (who then pays online or at the branch)."""
        data = s.StaffTripSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        booking = bookings.book(created_by_user_id=get_context(request).user_id, **data.validated_data)
        return created(s.BookingSerializer(booking).data)


class BookingCancelView(APIView):
    permission_classes = [RentalTeam]

    @extend_schema(request=s.BookingCancelSerializer, responses=s.BookingSerializer)
    def post(self, request, booking_id: int):
        data = s.BookingCancelSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        booking = bookings.cancel_by_staff(actor=get_context(request), booking_id=booking_id, **data.validated_data)
        return ok(s.BookingSerializer(booking).data)


class CheckOutView(APIView):
    permission_classes = [RentalTeam]

    @extend_schema(request=s.CheckOutSerializer, responses=s.BookingSerializer)
    def post(self, request, booking_id: int):
        data = s.CheckOutSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        booking = counter.check_out(actor=get_context(request), booking_id=booking_id, **data.validated_data)
        return ok(s.BookingSerializer(booking).data)


class CheckInView(APIView):
    permission_classes = [RentalTeam]

    @extend_schema(request=s.CheckInSerializer, responses=s.BookingSerializer)
    def post(self, request, booking_id: int):
        data = s.CheckInSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        booking = counter.check_in(actor=get_context(request), booking_id=booking_id, **data.validated_data)
        return ok(s.BookingSerializer(booking).data)


class ConditionPhotoView(APIView):
    permission_classes = [RentalTeam]
    parser_classes = [MultiPartParser]

    @extend_schema(request=s.ConditionPhotoSerializer, responses={201: None})
    def post(self, request, booking_id: int):
        data = s.ConditionPhotoSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        photo = counter.add_photo(actor=get_context(request), booking_id=booking_id, stage=data.validated_data["stage"],
                                  upload=data.validated_data["image"], caption=data.validated_data["caption"])
        return created({"url": photo.image.url})


class RateView(APIView):
    permission_classes = [RentalManagers]

    @extend_schema(request=s.RateWriteSerializer, responses=s.RateSerializer)
    def put(self, request, vehicle_id: int):
        data = s.RateWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        rate = fleet.set_rate(actor=get_context(request), vehicle_id=vehicle_id, **data.validated_data)
        return ok(s.RateSerializer(rate).data)


class ExtraWriteView(APIView):
    permission_classes = [RentalManagers]

    @extend_schema(request=s.ExtraWriteSerializer, responses=s.ExtraSerializer)
    def post(self, request):
        data = s.ExtraWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.ExtraSerializer(fleet.add_extra(actor=get_context(request), **data.validated_data)).data)


class SeasonView(APIView):
    permission_classes = [RentalManagers]

    @extend_schema(responses=s.SeasonSerializer(many=True))
    def get(self, request):
        return ok(s.SeasonSerializer(fleet.seasons(), many=True).data)

    @extend_schema(request=s.SeasonWriteSerializer, responses=s.SeasonSerializer)
    def post(self, request):
        data = s.SeasonWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.SeasonSerializer(fleet.add_season(actor=get_context(request), **data.validated_data)).data)


class FuelPriceListView(APIView):
    """Today's price of each energy (per litre, per kWh for electricity): refuelling and prepaid tanks use it."""

    permission_classes = [RentalManagers]

    @extend_schema(responses=s.FuelPriceSerializer(many=True))
    def get(self, request):
        return ok(s.FuelPriceSerializer(driving.fuel_prices(), many=True).data)


class FuelPriceView(APIView):
    permission_classes = [RentalManagers]

    @extend_schema(request=s.FuelPriceWriteSerializer, responses=s.FuelPriceSerializer)
    def put(self, request, energy: str):
        data = s.FuelPriceWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row = driving.set_fuel_price(actor=get_context(request), energy=energy, **data.validated_data)
        return ok(s.FuelPriceSerializer(row).data)
