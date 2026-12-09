from django.conf import settings
from rest_framework import serializers

from documentsio.models import Document, DocumentPage, ProcessingEvent


class ProcessingEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcessingEvent
        fields = ["id", "stage", "level", "message", "details", "duration_ms", "created_at"]


class DocumentPageSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentPage
        fields = ["id", "page_number", "sheet_name", "source", "text", "table", "ocr_confidence"]


class DocumentListSerializer(serializers.ModelSerializer):
    invoice_count = serializers.IntegerField(read_only=True, default=0)
    open_issue_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Document
        fields = [
            "id", "batch_id", "original_name", "file_type", "mime_type", "size_bytes", "status",
            "progress", "page_count", "ocr_page_count", "sheet_count", "error_message", "attempts",
            "duplicate_of", "invoice_count", "open_issue_count", "processing_ms", "processed_at",
            "created_at", "updated_at",
        ]
        read_only_fields = fields


class DocumentDetailSerializer(DocumentListSerializer):
    events = ProcessingEventSerializer(many=True, read_only=True)

    class Meta(DocumentListSerializer.Meta):
        fields = DocumentListSerializer.Meta.fields + ["sha256", "events"]
        read_only_fields = fields


class DocumentStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ["id", "status", "progress", "page_count", "parsed_pages", "error_message", "updated_at"]
        read_only_fields = fields


class DocumentUploadSerializer(serializers.Serializer):
    files = serializers.ListField(
        child=serializers.FileField(allow_empty_file=True, use_url=False), allow_empty=False
    )

    def validate_files(self, files):
        limit = settings.UPLOAD_MAX_FILES_PER_REQUEST
        if len(files) > limit:
            raise serializers.ValidationError(f"At most {limit} files per request.")
        return files


class RejectedFileSerializer(serializers.Serializer):
    filename = serializers.CharField()
    reason = serializers.CharField()


class UploadResultSerializer(serializers.Serializer):
    batch_id = serializers.UUIDField()
    accepted = DocumentListSerializer(many=True)
    rejected = RejectedFileSerializer(many=True)
