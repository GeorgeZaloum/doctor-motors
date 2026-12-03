from django.urls import path

from . import views

urlpatterns = [
    path("showcase/", views.PublicShowcaseView.as_view(), name="storefront-showcase"),
    path("manage/slots/", views.BoardView.as_view(), name="storefront-board"),
    path("manage/slots/swap/", views.SwapView.as_view(), name="storefront-swap"),
    path("manage/slots/<int:position>/", views.SlotView.as_view(), name="storefront-slot"),
    path("manage/slots/<int:position>/active/", views.SlotActiveView.as_view(), name="storefront-slot-active"),
    path("manage/slots/<int:position>/image/", views.SlotImageView.as_view(), name="storefront-slot-image"),
]
