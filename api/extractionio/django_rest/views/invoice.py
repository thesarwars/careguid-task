import django_filters
from django.db.models import Count, Prefetch, Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from extractionio.choices import ExtractionMethod, ReviewStatus
from extractionio.models import Invoice
from validationio.models import ValidationIssue

from ..helpers.corrections import CorrectionError, apply_corrections, set_review_decision
from ..serializers import (
    CorrectionInputSerializer,
    InvoiceDetailSerializer,
    InvoiceListSerializer,
    ReviewDecisionSerializer,
)


class InvoiceFilter(django_filters.FilterSet):
    supplier = django_filters.CharFilter(field_name="supplier_name", lookup_expr="icontains")
    customer = django_filters.CharFilter(field_name="customer_name", lookup_expr="icontains")
    number = django_filters.CharFilter(field_name="invoice_number", lookup_expr="icontains")
    date_from = django_filters.DateFilter(field_name="invoice_date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="invoice_date", lookup_expr="lte")
    total_min = django_filters.NumberFilter(field_name="total", lookup_expr="gte")
    total_max = django_filters.NumberFilter(field_name="total", lookup_expr="lte")
    review_status = django_filters.MultipleChoiceFilter(choices=ReviewStatus.choices)
    method = django_filters.ChoiceFilter(choices=ExtractionMethod.choices)
    has_issues = django_filters.BooleanFilter(method="filter_has_issues")

    class Meta:
        model = Invoice
        fields = ["document", "currency", "is_corrected"]

    def filter_has_issues(self, queryset, name, value):
        return queryset.filter(open_issue_count__gt=0) if value else queryset.filter(open_issue_count=0)


class InvoiceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Extracted invoices: inspect, correct, approve or reject. Scoped to the caller's documents."""

    queryset = Invoice.objects.none()
    filterset_class = InvoiceFilter
    ordering_fields = ["invoice_date", "total", "created_at", "overall_confidence", "supplier_name", "sequence"]
    ordering = ["-created_at", "sequence"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Invoice.objects.none()
        qs = (
            Invoice.objects.filter(document__owner=self.request.user)
            .select_related("document")
            .annotate(open_issue_count=Count("validation_issues",
                                             filter=Q(validation_issues__is_resolved=False), distinct=True))
        )
        if self.action != "list":
            qs = qs.prefetch_related(
                "line_items",
                "corrections__corrected_by",
                Prefetch("validation_issues", queryset=ValidationIssue.objects.order_by("is_resolved", "severity")),
            )
        return qs

    def get_serializer_class(self):
        return InvoiceListSerializer if self.action == "list" else InvoiceDetailSerializer

    def _detail(self, pk):
        return Response(InvoiceDetailSerializer(self.get_queryset().get(pk=pk)).data)

    @extend_schema(request=CorrectionInputSerializer, responses=InvoiceDetailSerializer)
    def partial_update(self, request, pk=None):
        invoice = self.get_object()
        payload = CorrectionInputSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        data = payload.validated_data
        try:
            apply_corrections(invoice, data.get("fields") or {}, data.get("line_items"), request.user,
                              data.get("reason", ""))
        except CorrectionError as exc:
            return Response({"errors": exc.errors}, status=status.HTTP_400_BAD_REQUEST)
        return self._detail(invoice.pk)

    @extend_schema(request=ReviewDecisionSerializer, responses=InvoiceDetailSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        invoice = self.get_object()
        body = ReviewDecisionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        set_review_decision(invoice, True, request.user, body.validated_data["note"])
        return self._detail(invoice.pk)

    @extend_schema(request=ReviewDecisionSerializer, responses=InvoiceDetailSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        invoice = self.get_object()
        body = ReviewDecisionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        set_review_decision(invoice, False, request.user, body.validated_data["note"])
        return self._detail(invoice.pk)
