from rest_framework import serializers

from ..models import Notification, Preference


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "title_ar", "title_en", "body_ar", "body_en", "link", "read_at", "created_at"]


class PreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Preference
        fields = ["email", "whatsapp"]


class PreferenceUpdateSerializer(serializers.Serializer):
    email = serializers.BooleanField(required=False)
    whatsapp = serializers.BooleanField(required=False)


class InboxFilterSerializer(serializers.Serializer):
    unread_only = serializers.BooleanField(required=False, default=False)


class CountSerializer(serializers.Serializer):
    unread = serializers.IntegerField()
