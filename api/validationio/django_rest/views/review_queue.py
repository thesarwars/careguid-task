from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from validationio.django_rest.helpers.runner import refresh_document_status
from validationio.models import ValidationIssue

from ..serializers import ValidationIssueSerializer


class ValidationIssueViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Validation issues across the caller's documents; resolve them individually."""

    queryset = ValidationIssue.objects.none()
    serializer_class = ValidationIssueSerializer
    filterset_fields = ["rule", "severity", "is_resolved", "document", "invoice", "field"]
    ordering_fields = ["created_at", "severity", "rule"]
    ordering = ["is_resolved", "-created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ValidationIssue.objects.none()
        return ValidationIssue.objects.filter(document__owner=self.request.user).select_related(
            "document", "invoice", "resolved_by"
        )

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        issue = self.get_object()
        issue.is_resolved, issue.resolved_by, issue.resolved_at = True, request.user, timezone.now()
        issue.save(update_fields=["is_resolved", "resolved_by", "resolved_at"])
        refresh_document_status(issue.document)
        return Response(ValidationIssueSerializer(issue).data)
