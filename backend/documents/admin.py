from django.contrib import admin

from .models import Document, DocumentPage


class DocumentPageInline(admin.TabularInline):
    model = DocumentPage
    extra = 0
    fields = ("page_number", "text")
    readonly_fields = ("page_number", "text")
    can_delete = False
    show_change_link = False


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "workspace", "file_type", "status", "page_count", "uploaded_by", "created_at")
    list_filter = ("status", "file_type")
    search_fields = ("title", "workspace__name", "uploaded_by__email")
    readonly_fields = ("file_type", "size_bytes", "status", "error", "page_count", "processed_at", "created_at")
    inlines = (DocumentPageInline,)
