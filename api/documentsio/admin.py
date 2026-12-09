from django.contrib import admin

from .models import Document, DocumentPage, ProcessingEvent


class DocumentPageInline(admin.TabularInline):
    model = DocumentPage
    extra = 0
    fields = ["page_number", "sheet_name", "source", "ocr_confidence"]
    readonly_fields = fields
    show_change_link = True


class ProcessingEventInline(admin.TabularInline):
    model = ProcessingEvent
    extra = 0
    readonly_fields = ["stage", "level", "message", "duration_ms", "created_at"]


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["original_name", "file_type", "status", "progress", "page_count", "owner", "created_at"]
    list_filter = ["status", "file_type"]
    search_fields = ["original_name", "sha256"]
    readonly_fields = ["id", "sha256", "size_bytes", "mime_type", "batch_id", "task_id", "processing_ms"]
    inlines = [ProcessingEventInline, DocumentPageInline]


@admin.register(DocumentPage)
class DocumentPageAdmin(admin.ModelAdmin):
    list_display = ["document", "page_number", "source", "ocr_confidence"]
    list_filter = ["source"]
