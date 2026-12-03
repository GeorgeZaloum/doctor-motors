from django.urls import path

from . import views

urlpatterns = [
    path("", views.InboxView.as_view(), name="notifications-inbox"),
    path("unread-count/", views.UnreadCountView.as_view(), name="notifications-unread"),
    path("read-all/", views.ReadAllView.as_view(), name="notifications-read-all"),
    path("preferences/", views.PreferenceView.as_view(), name="notifications-preferences"),
    path("<int:notification_id>/read/", views.ReadView.as_view(), name="notifications-read"),
]
