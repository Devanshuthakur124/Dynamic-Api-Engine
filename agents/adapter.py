"""Modular Antigravity AI agent adapter with Playwright DOM analysis fallback."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import requests
from django.conf import settings

from extractor.browser import fetch_rendered_page
from extractor.parser import parse_html_content

logger = logging.getLogger(__name__)


@dataclass
class AgentExtractionResult:
    """Result returned by an extraction agent adapter."""

    source_url: str
    final_url: str
    status_code: int
    extracted_data: dict[str, Any]
    execution_mode: str
    agent_metadata: dict[str, Any] = field(default_factory=dict)


class BaseAgentAdapter(ABC):
    """Abstract interface for webpage navigation and DOM analysis agents."""

    @abstractmethod
    def analyze_and_extract(self, url: str) -> AgentExtractionResult:
        """Navigate to ``url``, inspect its DOM, and return structured data."""


class PlaywrightDOMAgentAdapter(BaseAgentAdapter):
    """Playwright + BeautifulSoup DOM analyzer used as the local execution engine."""

    execution_mode = 'playwright_fallback'

    def __init__(self, fallback_reason: str | None = None) -> None:
        self.fallback_reason = fallback_reason

    def analyze_and_extract(self, url: str) -> AgentExtractionResult:
        logger.info('Running Playwright DOM analysis for %s', url)
        fetch_result = fetch_rendered_page(url)
        structured_data = parse_html_content(
            html=fetch_result.html,
            base_url=fetch_result.final_url,
            dom_telemetry=fetch_result.dom_telemetry,
        )

        agent_meta: dict[str, Any] = {
            'adapter': self.__class__.__name__,
            'antigravity_agent_available': False,
            'steps': [
                'validated_url_and_ssrf_policy',
                'navigated_with_headless_chromium',
                'inspected_live_dom_telemetry',
                'extracted_structured_content_with_beautifulsoup',
            ],
            'content_type': fetch_result.content_type,
        }
        if self.fallback_reason:
            agent_meta['fallback_reason'] = self.fallback_reason

        return AgentExtractionResult(
            source_url=fetch_result.requested_url,
            final_url=fetch_result.final_url,
            status_code=fetch_result.status_code,
            extracted_data=structured_data,
            execution_mode=self.execution_mode,
            agent_metadata=agent_meta,
        )


class AntigravityAgentAdapter(BaseAgentAdapter):
    """Adapter for a configured Antigravity AI agent endpoint with honest fallback."""

    execution_mode = 'antigravity_api'

    def __init__(self, api_url: str, api_key: str) -> None:
        self.api_url = api_url.rstrip('/')
        self.api_key = api_key

    def analyze_and_extract(self, url: str) -> AgentExtractionResult:
        logger.info('Dispatching URL %s to Antigravity agent API %s', url, self.api_url)
        resp = requests.post(
            f'{self.api_url}/extract',
            json={'url': url},
            headers={'Authorization': f'Bearer {self.api_key}'},
            timeout=30,
        )
        resp.raise_for_status()
        payload = resp.json()
        return AgentExtractionResult(
            source_url=url,
            final_url=payload.get('final_url', url),
            status_code=int(payload.get('status_code', 200)),
            extracted_data=payload['data'],
            execution_mode=self.execution_mode,
            agent_metadata={
                'adapter': self.__class__.__name__,
                'antigravity_agent_available': True,
                'agent_run_id': payload.get('run_id'),
            },
        )


def get_agent_adapter() -> BaseAgentAdapter:
    """Return the configured agent adapter, falling back transparently to Playwright."""
    mode = getattr(settings, 'ANTIGRAVITY_AGENT_MODE', 'auto').lower()
    api_url = getattr(settings, 'ANTIGRAVITY_API_URL', '').strip()
    api_key = getattr(settings, 'ANTIGRAVITY_API_KEY', '').strip()

    if mode == 'playwright_fallback':
        return PlaywrightDOMAgentAdapter(
            fallback_reason='Configured to use local Playwright DOM analyzer.'
        )

    if api_url and api_key:
        return AntigravityAgentAdapter(api_url=api_url, api_key=api_key)

    return PlaywrightDOMAgentAdapter(
        fallback_reason=(
            'External Antigravity agent API is not configured in this environment; '
            'using Playwright browser automation and BeautifulSoup DOM analyzer.'
        )
    )
