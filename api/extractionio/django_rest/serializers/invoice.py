from rest_framework import serializers

from extractionio.choices import CORRECTABLE_FIELDS
from extractionio.models import Correction, Invoice, LineItem
from validationio.models import ValidationIssue


class LineItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = LineItem
        fields = ["id", "position", "description", "quantity", "unit_price", "amount"]


class CorrectionSerializer(serializers.ModelSerializer):
    corrected_by = serializers.CharField(source="corrected_by.username", default=None, read_only=True)

    class Meta:
        model = Correction
        fields = ["id", "field", "old_value", "new_value", "reason", "corrected_by", "created_at"]


class InvoiceIssueSerializer(serializers.ModelSerializer):
    class Meta:
        model = ValidationIssue
        fields = ["id", "rule", "severity", "field", "message", "details", "is_resolved", "created_at"]


class InvoiceListSerializer(serializers.ModelSerializer):
    document_name = serializers.CharField(source="document.original_name", read_only=True)
    open_issue_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Invoice
        fields = [
            "id", "document", "document_name", "sequence", "page_start", "page_end",
            "invoice_number", "invoice_date", "supplier_name", "customer_name", "subtotal", "tax",
            "total", "currency", "overall_confidence", "review_status", "is_corrected", "method",
            "open_issue_count", "created_at", "updated_at",
        ]
        read_only_fields = fields


class InvoiceDetailSerializer(InvoiceListSerializer):
    line_items = LineItemSerializer(many=True, read_only=True)
    corrections = CorrectionSerializer(many=True, read_only=True)
    validation_issues = InvoiceIssueSerializer(many=True, read_only=True)

    class Meta(InvoiceListSerializer.Meta):
        fields = InvoiceListSerializer.Meta.fields + [
            "field_confidence", "extraction_notes", "model_name", "prompt_version", "raw_output",
            "line_items", "corrections", "validation_issues",
        ]
        read_only_fields = fields


class LineItemInputSerializer(serializers.Serializer):
    description = serializers.CharField(allow_null=True, allow_blank=True, required=False, max_length=2000)
    quantity = serializers.CharField(allow_null=True, allow_blank=True, required=False, max_length=50)
    unit_price = serializers.CharField(allow_null=True, allow_blank=True, required=False, max_length=50)
    amount = serializers.CharField(allow_null=True, allow_blank=True, required=False, max_length=50)


class CorrectionInputSerializer(serializers.Serializer):
    """Values arrive as strings (or null to clear) and are parsed by the correction helper."""

    fields = serializers.DictField(
        child=serializers.CharField(allow_null=True, allow_blank=True, max_length=255), required=False
    )
    line_items = LineItemInputSerializer(many=True, required=False, allow_null=True)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500, default="")

    def validate_fields(self, value):
        unknown = set(value) - set(CORRECTABLE_FIELDS)
        if unknown:
            raise serializers.ValidationError(f"Not correctable: {', '.join(sorted(unknown))}")
        return value

    def validate(self, attrs):
        if not attrs.get("fields") and attrs.get("line_items") is None:
            raise serializers.ValidationError("Provide 'fields' and/or 'line_items'.")
        return attrs


class ReviewDecisionSerializer(serializers.Serializer):
    note = serializers.CharField(required=False, allow_blank=True, max_length=500, default="")
