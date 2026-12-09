import django_filters
from django.db.models import Count, Q
from django.http import FileResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from documentsio.choices import TERMINAL_STATUSES, DocumentStatus, EventLevel, ProcessingStage
from documentsio.models import Document

from ..helpers.attach import attach_many
from ..helpers.enqueue import enqueue_processing
from ..helpers.events import log_event
from ..serializers import (
    DocumentDetailSerializer,
    DocumentListSerializer,
    DocumentPageSerializer,
    DocumentStatusSerializer,
    DocumentUploadSerializer,
    UploadResultSerializer,
)


class DocumentFilter(django_filters.FilterSet):
    name = django_filters.CharFilter(field_name="original_name", lookup_expr="icontains")
    created_after = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lte")

    class Meta:
        model = Document
        fields = ["status", "file_type", "batch_id"]


class DocumentViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """Upload, list, inspect, reprocess and download documents. Always scoped to the caller."""

    filterset_class = DocumentFilter
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    ordering_fields = ["created_at", "original_name", "status", "page_count"]
    ordering = ["-created_at"]

    queryset = Document.objects.none()  # for schema generation; real queryset is per-user

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Document.objects.none()
        qs = Document.objects.filter(owner=self.request.user)
        if self.action in ("list", "retrieve"):
            qs = qs.annotate(
                invoice_count=Count("invoices", distinct=True),
                open_issue_count=Count(
                    "validation_issues", filter=Q(validation_issues__is_resolved=False), distinct=True
                ),
            )
        if self.action == "retrieve":
            qs = qs.prefetch_related("events")
        return qs

    def get_serializer_class(self):
        return {
            "retrieve": DocumentDetailSerializer,
            "create": DocumentUploadSerializer,
            "status": DocumentStatusSerializer,
            "bulk_status": DocumentStatusSerializer,
            "pages": DocumentPageSerializer,
        }.get(self.action, DocumentListSerializer)

    def get_throttles(self):
        if self.action == "create":
            self.throttle_scope = "uploads"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    @extend_schema(request={"multipart/form-data": DocumentUploadSerializer}, responses=UploadResultSerializer)
    def create(self, request):
        serializer = DocumentUploadSerializer(data={"files": request.FILES.getlist("files")})
        serializer.is_valid(raise_exception=True)
        batch_id, accepted, rejected = attach_many(request.user, serializer.validated_data["files"])
        for document in accepted:
            enqueue_processing(document)
        body = UploadResultSerializer(
            {"batch_id": batch_id, "accepted": accepted, "rejected": [r.__dict__ for r in rejected]}
        ).data
        code = status.HTTP_201_CREATED if accepted else status.HTTP_400_BAD_REQUEST
        return Response(body, status=code)

    @action(detail=True, methods=["get"])
    def status(self, request, pk=None):
        return Response(DocumentStatusSerializer(self.get_object()).data)

    @extend_schema(
        operation_id="documents_bulk_status",
        parameters=[OpenApiParameter("ids", str, description="Comma-separated document ids")],
        responses=DocumentStatusSerializer(many=True),
    )
    @action(detail=False, methods=["get"], url_path="status")
    def bulk_status(self, request):
        ids = [i for i in request.query_params.get("ids", "").split(",") if i][:200]
        try:
            docs = self.get_queryset().filter(pk__in=ids)
            return Response(DocumentStatusSerializer(docs, many=True).data)
        except Exception:  # malformed UUIDs
            return Response({"detail": "ids must be comma-separated UUIDs."}, status=400)

    @action(detail=True, methods=["get"])
    def pages(self, request, pk=None):
        document = self.get_object()
        page = self.paginate_queryset(document.pages.all())
        return self.get_paginated_response(DocumentPageSerializer(page, many=True).data)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        document = self.get_object()
        return FileResponse(
            document.file.open("rb"), as_attachment=True, filename=document.original_name,
            content_type=document.mime_type,
        )

    @action(detail=True, methods=["post"])
    def reprocess(self, request, pk=None):
        document = self.get_object()
        if document.status not in TERMINAL_STATUSES:
            return Response(
                {"detail": "Document is still being processed."}, status=status.HTTP_409_CONFLICT
            )
        Document.objects.filter(pk=document.pk).update(status=DocumentStatus.QUEUED, progress=0)
        log_event(document, ProcessingStage.REPROCESS, "Reprocessing requested", EventLevel.INFO,
                  {"by": request.user.username})
        enqueue_processing(document)
        return Response(DocumentStatusSerializer(Document.objects.get(pk=document.pk)).data,
                        status=status.HTTP_202_ACCEPTED)

    @action(detail=False, methods=["post"], url_path="reprocess-failed")
    def reprocess_failed(self, request):
        failed = list(self.get_queryset().filter(status=DocumentStatus.FAILED)[:500])
        for document in failed:
            Document.objects.filter(pk=document.pk).update(status=DocumentStatus.QUEUED, progress=0)
            log_event(document, ProcessingStage.REPROCESS, "Bulk reprocess of failed jobs",
                      details={"by": request.user.username})
            enqueue_processing(document)
        return Response({"queued": len(failed), "ids": [str(d.pk) for d in failed]},
                        status=status.HTTP_202_ACCEPTED)

    def perform_destroy(self, instance):
        instance.file.delete(save=False)
        instance.delete()
