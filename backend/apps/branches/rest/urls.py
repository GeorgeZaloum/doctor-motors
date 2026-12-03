from django.urls import path

from . import views

urlpatterns = [
    path("", views.PublicBranchListView.as_view(), name="branch-list"),
    path("<int:branch_id>/", views.PublicBranchDetailView.as_view(), name="branch-detail"),
    path("<int:branch_id>/holidays/", views.PublicHolidayListView.as_view(), name="branch-holidays"),
    path("manage/", views.ManageBranchListView.as_view(), name="branch-manage"),
    path("manage/<int:branch_id>/", views.ManageBranchDetailView.as_view(), name="branch-manage-detail"),
    path("manage/<int:branch_id>/hours/", views.ManageHoursView.as_view(), name="branch-manage-hours"),
    path("manage/holidays/", views.ManageHolidayListView.as_view(), name="branch-manage-holidays"),
    path("manage/holidays/<int:holiday_id>/", views.ManageHolidayDetailView.as_view(), name="branch-manage-holiday"),
]
