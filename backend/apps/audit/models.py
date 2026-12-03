from django.db import models


class AuditEntry(models.Model):
    """One write a staff member made through the API: who, as which role, what, when, from where.
    Request bodies are never stored (they may hold passwords, card data or ID numbers)."""

    at = models.DateTimeField(auto_now_add=True, db_index=True)
    user_id = models.BigIntegerField(db_index=True)  # owned by identity
    role = models.CharField(max_length=32)
    branch_id = models.BigIntegerField(null=True, blank=True, db_index=True)  # owned by branches
    method = models.CharField(max_length=8)
    path = models.CharField(max_length=300)
    status_code = models.PositiveSmallIntegerField()
    ip_address = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-at", "-id"]
