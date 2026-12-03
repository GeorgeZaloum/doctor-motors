from django.urls import path

from . import inspection_views as inspect
from . import public_views as public
from . import staff_views as staff

urlpatterns = [
    # public
    path("options/", public.OptionsView.as_view(), name="catalog-options"),
    path("makes/", public.MakeListView.as_view(), name="catalog-makes"),
    path("makes/<int:make_id>/models/", public.ModelListView.as_view(), name="catalog-models"),
    path("features/", public.FeatureListView.as_view(), name="catalog-features"),
    path("showroom/", public.ShowroomView.as_view(), name="catalog-showroom"),
    path("showroom/facets/", public.FacetsView.as_view(), name="catalog-facets"),
    path("showroom/<int:vehicle_id>/", public.PublicVehicleView.as_view(), name="catalog-public-vehicle"),
    path("showroom/<int:vehicle_id>/doctor-check/", public.PublicVehicleReportView.as_view(),
         name="catalog-public-report"),
    path("doctor-check/verify/<str:code>/", public.VerifyReportView.as_view(), name="catalog-verify-report"),
    # staff
    path("manage/makes/", staff.MakeWriteView.as_view(), name="catalog-manage-makes"),
    path("manage/makes/<int:make_id>/models/", staff.ModelWriteView.as_view(), name="catalog-manage-models"),
    path("manage/features/", staff.FeatureWriteView.as_view(), name="catalog-manage-features"),
    path("manage/import/", staff.ImportView.as_view(), name="catalog-import"),
    path("manage/import/template/", staff.ImportTemplateView.as_view(), name="catalog-import-template"),
    path("vehicles/", staff.StaffVehicleListView.as_view(), name="catalog-vehicles"),
    path("vehicles/aging/", staff.AgingReportView.as_view(), name="catalog-aging"),
    path("vehicles/<int:vehicle_id>/", staff.StaffVehicleDetailView.as_view(), name="catalog-vehicle"),
    path("vehicles/<int:vehicle_id>/move/", staff.VehicleMoveView.as_view(), name="catalog-vehicle-move"),
    path("vehicles/<int:vehicle_id>/history/", staff.VehicleHistoryView.as_view(), name="catalog-vehicle-history"),
    path("vehicles/<int:vehicle_id>/photos/", staff.PhotoListView.as_view(), name="catalog-photos"),
    path("vehicles/<int:vehicle_id>/photos/order/", staff.PhotoOrderView.as_view(), name="catalog-photo-order"),
    path("vehicles/<int:vehicle_id>/photos/<int:photo_id>/", staff.PhotoDetailView.as_view(), name="catalog-photo"),
    path("vehicles/<int:vehicle_id>/photos/<int:photo_id>/cover/", staff.PhotoCoverView.as_view(),
         name="catalog-photo-cover"),
    path("vehicles/<int:vehicle_id>/inspections/", inspect.VehicleInspectionsView.as_view(),
         name="catalog-inspections"),
    path("inspections/<int:report_id>/", inspect.InspectionDetailView.as_view(), name="catalog-inspection"),
    path("inspections/<int:report_id>/items/", inspect.InspectionItemsView.as_view(), name="catalog-inspection-items"),
    path("inspections/<int:report_id>/photo/", inspect.InspectionItemPhotoView.as_view(),
         name="catalog-inspection-photo"),
    path("inspections/<int:report_id>/complete/", inspect.InspectionCompleteView.as_view(),
         name="catalog-inspection-complete"),
    path("transfers/", staff.TransferListView.as_view(), name="catalog-transfers"),
    path("transfers/<int:transfer_id>/complete/", staff.TransferCompleteView.as_view(),
         name="catalog-transfer-complete"),
    path("transfers/<int:transfer_id>/cancel/", staff.TransferCancelView.as_view(), name="catalog-transfer-cancel"),
]
