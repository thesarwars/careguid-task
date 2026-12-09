from rest_framework import serializers

from extractionio.django_rest.serializers import InvoiceListSerializer


class SearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(max_length=500, trim_whitespace=True)
    mode = serializers.ChoiceField(choices=["keyword", "semantic", "hybrid"], default="hybrid")
    limit = serializers.IntegerField(min_value=1, max_value=100, default=20)
    supplier = serializers.CharField(required=False, max_length=255)
    customer = serializers.CharField(required=False, max_length=255)
    currency = serializers.CharField(required=False, max_length=3)
    review_status = serializers.CharField(required=False, max_length=20)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    total_min = serializers.DecimalField(required=False, max_digits=18, decimal_places=4)
    total_max = serializers.DecimalField(required=False, max_digits=18, decimal_places=4)
    file_type = serializers.CharField(required=False, max_length=20)
    document = serializers.UUIDField(required=False)


class InvoiceHitSerializer(InvoiceListSerializer):
    score = serializers.FloatField(read_only=True)

    class Meta(InvoiceListSerializer.Meta):
        fields = InvoiceListSerializer.Meta.fields + ["score"]
        read_only_fields = fields


class PageHitSerializer(serializers.Serializer):
    document = serializers.UUIDField(source="document_id")
    document_name = serializers.CharField(source="document.original_name")
    page_number = serializers.IntegerField()
    sheet_name = serializers.CharField()
    snippet = serializers.CharField()
    score = serializers.FloatField(source="rank")


class SearchResultSerializer(serializers.Serializer):
    query = serializers.CharField()
    mode = serializers.CharField()
    semantic_available = serializers.BooleanField()
    notice = serializers.CharField(allow_null=True)
    invoices = InvoiceHitSerializer(many=True)
    pages = PageHitSerializer(many=True)
