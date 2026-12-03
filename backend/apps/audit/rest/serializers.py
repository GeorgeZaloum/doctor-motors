from rest_framework import serializers

from ..models import AuditEntry


class AuditFilterSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=False, min_value=1)
    branch_id = serializers.IntegerField(required=False, min_value=1)
    since = serializers.DateTimeField(required=False)
    until = serializers.DateTimeField(required=False)


class AuditEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEntry
        fields = ["id", "at", "user_id", "role", "branch_id", "method", "path", "status_code", "ip_address"]
