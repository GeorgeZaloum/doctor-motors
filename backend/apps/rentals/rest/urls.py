from django.urls import path

from . import views as v

urlpatterns = [
    path("fleet/", v.FleetView.as_view(), name="rentals-fleet"),
    path("fleet/<int:vehicle_id>/calendar/", v.CalendarView.as_view(), name="rentals-calendar"),
    path("extras/", v.ExtrasView.as_view(), name="rentals-extras"),
    path("quote/", v.QuoteView.as_view(), name="rentals-quote"),
    path("me/bookings/", v.MyBookingListView.as_view(), name="rentals-my-bookings"),
    path("me/bookings/<int:booking_id>/cancel/", v.MyBookingCancelView.as_view(), name="rentals-my-cancel"),
    path("bookings/", v.BookingListView.as_view(), name="rentals-bookings"),
    path("bookings/<int:booking_id>/cancel/", v.BookingCancelView.as_view(), name="rentals-cancel"),
    path("bookings/<int:booking_id>/check-out/", v.CheckOutView.as_view(), name="rentals-check-out"),
    path("bookings/<int:booking_id>/check-in/", v.CheckInView.as_view(), name="rentals-check-in"),
    path("bookings/<int:booking_id>/photos/", v.ConditionPhotoView.as_view(), name="rentals-photos"),
    path("manage/rates/<int:vehicle_id>/", v.RateView.as_view(), name="rentals-rate"),
    path("manage/extras/", v.ExtraWriteView.as_view(), name="rentals-extras-manage"),
    path("manage/seasons/", v.SeasonView.as_view(), name="rentals-seasons"),
    path("manage/fuel-prices/", v.FuelPriceListView.as_view(), name="rentals-fuel-prices"),
    path("manage/fuel-prices/<str:energy>/", v.FuelPriceView.as_view(), name="rentals-fuel-price"),
]
