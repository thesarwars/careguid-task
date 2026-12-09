from django.contrib import admin

from .models import Correction, Invoice, LineItem


class LineItemInline(admin.TabularInline):
    model = LineItem
    extra = 0


class CorrectionInline(admin.TabularInline):
    model = Correction
    extra = 0
    readonly_fields = ["field", "old_value", "new_value", "reason", "corrected_by", "created_at"]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = [
        "invoice_number", "supplier_name", "invoice_date", "total", "currency", "review_status", "document",
    ]
    list_filter = ["review_status", "method", "currency"]
    search_fields = ["invoice_number", "supplier_name", "customer_name"]
    exclude = ["embedding"]
    inlines = [LineItemInline, CorrectionInline]
