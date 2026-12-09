from rest_framework import serializers

from validationio.models import ValidationIssue


class ValidationIssueSerializer(serializers.ModelSerializer):
    document_name = serializers.CharField(source="document.original_name", read_only=True)
    invoice_number = serializers.CharField(source="invoice.invoice_number", default=None, read_only=True)
    resolved_by = serializers.CharField(source="resolved_by.username", default=None, read_only=True)

    class Meta:
        model = ValidationIssue
        fields = ["id", "document", "document_name", "invoice", "invoice_number", "rule", "severity", "field",
                  "message", "details", "is_resolved", "resolved_by", "resolved_at", "created_at"]
        read_only_fields = fields
