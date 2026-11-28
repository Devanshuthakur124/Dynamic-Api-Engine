"""Database models for storing website extraction history and JSON results."""

import uuid
from django.db import models


class ExtractionRecord(models.Model):
    """Stores a single website extraction attempt and its structured JSON output."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PROCESSING = 'processing', 'Processing'
        SUCCESS = 'success', 'Success'
        FAILED = 'failed', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_url = models.URLField(max_length=2048, db_index=True)
    final_url = models.URLField(max_length=2048, blank=True, default='')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    http_status_code = models.IntegerField(null=True, blank=True)
    execution_mode = models.CharField(max_length=40, default='playwright_fallback')
    data = models.JSONField(default=dict, blank=True)
    agent_metadata = models.JSONField(default=dict, blank=True)
    error_code = models.CharField(max_length=64, blank=True, default='')
    error_message = models.TextField(blank=True, default='')
    processing_time_ms = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.source_url} [{self.status}] ({self.id})'
