from django.contrib import admin

from .models import CrossVerification, CrossVerificationItem, ValidationIssue


@admin.register(ValidationIssue)
class ValidationIssueAdmin(admin.ModelAdmin):
    list_display = ["rule", "severity", "field", "message", "is_resolved", "document", "created_at"]
    list_filter = ["rule", "severity", "is_resolved"]


class CrossVerificationItemInline(admin.TabularInline):
    model = CrossVerificationItem
    extra = 0


@admin.register(CrossVerification)
class CrossVerificationAdmin(admin.ModelAdmin):
    list_display = ["source_document", "target_document", "status", "created_at"]
    inlines = [CrossVerificationItemInline]
