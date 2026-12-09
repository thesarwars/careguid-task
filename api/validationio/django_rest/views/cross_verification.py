from django.db import transaction
from rest_framework import mixins, viewsets

from validationio.models import CrossVerification
from validationio.tasks import cross_verify

from ..serializers import CrossVerificationDetailSerializer, CrossVerificationSerializer


class CrossVerificationViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """Compare the invoices of two processed documents (PDF<->PDF or PDF<->Excel/CSV)."""

    queryset = CrossVerification.objects.none()
    filterset_fields = ["status", "source_document", "target_document"]
    ordering = ["-created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CrossVerification.objects.none()
        qs = CrossVerification.objects.filter(owner=self.request.user).select_related(
            "source_document", "target_document"
        )
        return qs.prefetch_related("items") if self.action == "retrieve" else qs

    def get_serializer_class(self):
        return CrossVerificationDetailSerializer if self.action in ("retrieve", "create") else CrossVerificationSerializer

    def perform_create(self, serializer):
        verification = serializer.save(owner=self.request.user)
        transaction.on_commit(lambda: cross_verify.delay(verification.pk))
