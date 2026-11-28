"""Django admin registration for extraction records."""

from django.contrib import admin
from .models import ExtractionRecord


@admin.register(ExtractionRecord)
class ExtractionRecordAdmin(admin.ModelAdmin):
    list_display = ('id', 'source_url', 'status', 'execution_mode', 'processing_time_ms', 'created_at')
    list_filter = ('status', 'execution_mode', 'created_at')
    search_fields = ('id', 'source_url', 'final_url')
    readonly_fields = ('id', 'created_at', 'updated_at')
