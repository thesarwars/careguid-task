from rest_framework import serializers

from documentsio.choices import DocumentStatus
from documentsio.models import Document
from validationio.models import CrossVerification, CrossVerificationItem


class CrossVerificationItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CrossVerificationItem
        fields = ["id", "invoice_number", "source_invoice", "target_invoice", "outcome", "differences"]


class CrossVerificationSerializer(serializers.ModelSerializer):
    source_name = serializers.CharField(source="source_document.original_name", read_only=True)
    target_name = serializers.CharField(source="target_document.original_name", read_only=True)

    class Meta:
        model = CrossVerification
        fields = ["id", "source_document", "source_name", "target_document", "target_name", "status",
                  "tolerance", "summary", "error_message", "created_at", "completed_at"]
        read_only_fields = ["status", "summary", "error_message", "created_at", "completed_at"]

    def _own_document(self, document: Document) -> Document:
        if document.owner_id != self.context["request"].user.pk:
            raise serializers.ValidationError("Document not found.")
        if document.status not in (DocumentStatus.COMPLETED, DocumentStatus.NEEDS_REVIEW):
            raise serializers.ValidationError("Document has not finished processing.")
        return document

    def validate_source_document(self, value):
        return self._own_document(value)

    def validate_target_document(self, value):
        return self._own_document(value)

    def validate_tolerance(self, value):
        if value < 0:
            raise serializers.ValidationError("Tolerance cannot be negative.")
        return value

    def validate(self, attrs):
        if attrs["source_document"] == attrs["target_document"]:
            raise serializers.ValidationError("Choose two different documents.")
        return attrs


class CrossVerificationDetailSerializer(CrossVerificationSerializer):
    items = CrossVerificationItemSerializer(many=True, read_only=True)

    class Meta(CrossVerificationSerializer.Meta):
        fields = CrossVerificationSerializer.Meta.fields + ["items"]
