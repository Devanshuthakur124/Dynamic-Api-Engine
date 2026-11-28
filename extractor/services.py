"""Service layer orchestrating URL validation, agent execution, and persistence."""

from __future__ import annotations

import logging
import time

from agents.adapter import get_agent_adapter

from .exceptions import ExtractionError
from .models import ExtractionRecord
from .validators import validate_target_url

logger = logging.getLogger(__name__)


def extract_website_data(
    raw_url: str,
    force_refresh: bool = False,
) -> tuple[ExtractionRecord, bool]:
    """Validate URL, check cache, run extraction agent, and persist the result.

    Returns a tuple of ``(ExtractionRecord, is_cached)``.
    """
    normalized_url = validate_target_url(raw_url, resolve_dns=True, check_robots=True)

    if not force_refresh:
        existing = (
            ExtractionRecord.objects.filter(
                source_url=normalized_url,
                status=ExtractionRecord.Status.SUCCESS,
            )
            .order_by('-created_at')
            .first()
        )
        if existing is not None:
            logger.info('Returning cached extraction %s for %s', existing.id, normalized_url)
            return existing, True

    record = ExtractionRecord.objects.create(
        source_url=normalized_url,
        status=ExtractionRecord.Status.PROCESSING,
    )

    started = time.monotonic()
    adapter = get_agent_adapter()

    try:
        result = adapter.analyze_and_extract(normalized_url)
    except ExtractionError as exc:
        elapsed_ms = int((time.monotonic() - started) * 1000)
        record.status = ExtractionRecord.Status.FAILED
        record.error_code = exc.code
        record.error_message = str(exc)
        record.processing_time_ms = elapsed_ms
        record.save(
            update_fields=[
                'status',
                'error_code',
                'error_message',
                'processing_time_ms',
                'updated_at',
            ]
        )
        raise
    except Exception as exc:
        elapsed_ms = int((time.monotonic() - started) * 1000)
        logger.exception('Unexpected extraction failure for %s', normalized_url)
        record.status = ExtractionRecord.Status.FAILED
        record.error_code = 'unexpected_error'
        record.error_message = str(exc)
        record.processing_time_ms = elapsed_ms
        record.save(
            update_fields=[
                'status',
                'error_code',
                'error_message',
                'processing_time_ms',
                'updated_at',
            ]
        )
        raise ExtractionError(f'Unexpected extraction failure: {exc}') from exc

    elapsed_ms = int((time.monotonic() - started) * 1000)
    record.final_url = result.final_url
    record.status = ExtractionRecord.Status.SUCCESS
    record.http_status_code = result.status_code
    record.execution_mode = result.execution_mode
    record.data = result.extracted_data
    record.agent_metadata = result.agent_metadata
    record.processing_time_ms = elapsed_ms
    record.save(
        update_fields=[
            'final_url',
            'status',
            'http_status_code',
            'execution_mode',
            'data',
            'agent_metadata',
            'processing_time_ms',
            'updated_at',
        ]
    )
    return record, False
