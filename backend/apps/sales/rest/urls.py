from django.urls import path

from . import views as v

urlpatterns = [
    path("leads/public/", v.PublicLeadView.as_view(), name="sales-public-lead"),
    path("me/test-drives/", v.MyTestDriveListView.as_view(), name="sales-my-test-drives"),
    path("me/test-drives/<int:drive_id>/cancel/", v.MyTestDriveCancelView.as_view(), name="sales-my-test-drive-cancel"),
    path("me/reservations/", v.MyReservationListView.as_view(), name="sales-my-reservations"),
    path("me/reservations/<int:reservation_id>/cancel/", v.MyReservationCancelView.as_view(),
         name="sales-my-reservation-cancel"),
    path("me/deals/", v.MyDealListView.as_view(), name="sales-my-deals"),
    path("me/deals/<int:deal_id>/sign/", v.MyDealSignView.as_view(), name="sales-my-deal-sign"),
    path("me/wishlist/", v.MyWishlistView.as_view(), name="sales-my-wishlist"),
    path("me/wishlist/<int:vehicle_id>/", v.MyWishlistItemView.as_view(), name="sales-my-wish"),
    path("me/saved-searches/", v.MySavedSearchListView.as_view(), name="sales-my-searches"),
    path("me/saved-searches/<int:search_id>/", v.MySavedSearchDetailView.as_view(), name="sales-my-search"),
    path("leads/", v.LeadListView.as_view(), name="sales-leads"),
    path("leads/<int:lead_id>/", v.LeadDetailView.as_view(), name="sales-lead"),
    path("test-drives/", v.TestDriveListView.as_view(), name="sales-test-drives"),
    path("test-drives/<int:drive_id>/move/", v.TestDriveMoveView.as_view(), name="sales-test-drive-move"),
    path("reservations/", v.ReservationListView.as_view(), name="sales-reservations"),
    path("deals/", v.DealListView.as_view(), name="sales-deals"),
    path("deals/<int:deal_id>/", v.DealDetailView.as_view(), name="sales-deal"),
    path("deals/<int:deal_id>/terms/", v.DealTermsView.as_view(), name="sales-deal-terms"),
    path("deals/<int:deal_id>/request-approval/", v.DealApprovalRequestView.as_view(), name="sales-deal-ask"),
    path("deals/<int:deal_id>/decision/", v.DealDecisionView.as_view(), name="sales-deal-decision"),
    path("deals/<int:deal_id>/contract/", v.DealContractView.as_view(), name="sales-deal-contract"),
    path("deals/<int:deal_id>/deliver/", v.DealDeliverView.as_view(), name="sales-deal-deliver"),
    path("deals/<int:deal_id>/cancel/", v.DealCancelView.as_view(), name="sales-deal-cancel"),
]
