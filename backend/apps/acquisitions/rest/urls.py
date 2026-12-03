from django.urls import path

from . import views

urlpatterns = [
    path("estimate/", views.EstimateView.as_view(), name="acq-estimate"),
    path("me/requests/", views.MyRequestListView.as_view(), name="acq-my-requests"),
    path("me/requests/<int:request_id>/", views.MyRequestDetailView.as_view(), name="acq-my-request"),
    path("me/requests/<int:request_id>/photos/", views.MyRequestPhotoView.as_view(), name="acq-my-photos"),
    path("me/requests/<int:request_id>/cancel/", views.MyRequestCancelView.as_view(), name="acq-my-cancel"),
    path("me/requests/<int:request_id>/offer/answer/", views.MyOfferAnswerView.as_view(), name="acq-my-answer"),
    path("me/trade-in-credits/", views.MyCreditsView.as_view(), name="acq-my-credits"),
    path("requests/", views.StaffRequestListView.as_view(), name="acq-requests"),
    path("requests/<int:request_id>/", views.StaffRequestDetailView.as_view(), name="acq-request"),
    path("requests/<int:request_id>/schedule/", views.ScheduleView.as_view(), name="acq-schedule"),
    path("requests/<int:request_id>/appraise/", views.AppraiseView.as_view(), name="acq-appraise"),
    path("requests/<int:request_id>/offer/", views.MakeOfferView.as_view(), name="acq-offer"),
    path("requests/<int:request_id>/complete/", views.CompletePurchaseView.as_view(), name="acq-complete"),
    path("valuation-bases/", views.ValuationBaseView.as_view(), name="acq-bases"),
]
