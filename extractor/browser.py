"""Playwright browser automation for safe, dynamic webpage rendering and DOM inspection."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from django.conf import settings
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from .exceptions import (
    AccessRestrictedError,
    FetchFailedError,
    FetchTimeoutError,
    SSRFBlockedError,
    UnsupportedContentError,
)
from .validators import validate_public_host

logger = logging.getLogger(__name__)

ANTI_BOT_INDICATORS = (
    'cf-turnstile',
    'g-recaptcha',
    'h-captcha',
    'challenge-platform',
    'just a moment...',
    'verify you are human',
)


@dataclass
class BrowserFetchResult:
    """Container for rendered HTML and live DOM telemetry from Playwright."""

    requested_url: str
    final_url: str
    status_code: int
    content_type: str
    html: str
    dom_telemetry: dict[str, Any] = field(default_factory=dict)


def _detect_access_gate(status_code: int, html_lower: str, title_lower: str) -> str | None:
    """Return a reason string if the page is gated by auth, CAPTCHA, or anti-bot challenge."""
    if status_code in (401, 403):
        return f'Target website returned HTTP {status_code} (access restricted).'

    if 'just a moment' in title_lower or 'attention required' in title_lower:
        return 'Target website presented an anti-bot challenge page.'

    for indicator in ANTI_BOT_INDICATORS:
        if indicator in html_lower:
            return f'Target website is protected by a CAPTCHA or anti-bot gate ({indicator}).'

    return None


def _configure_browser_env() -> None:
    """Point Playwright to a project-local browser cache when present (e.g. Render builds)."""
    if os.environ.get('PLAYWRIGHT_BROWSERS_PATH'):
        return
    local_browsers = Path(settings.BASE_DIR) / '.playwright-browsers'
    if local_browsers.is_dir():
        os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(local_browsers)


def fetch_rendered_page(url: str) -> BrowserFetchResult:
    """Navigate to ``url`` using headless Chromium and return rendered HTML + DOM metrics."""
    timeout_ms = getattr(settings, 'EXTRACTOR_TIMEOUT_MS', 20000)
    max_bytes = getattr(settings, 'EXTRACTOR_MAX_CONTENT_BYTES', 5 * 1024 * 1024)
    user_agent = getattr(settings, 'EXTRACTOR_USER_AGENT', 'DynamicAPIEngine/1.0')
    _configure_browser_env()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-gpu',
                    '--disable-extensions',
                ],
            )
            try:
                context = browser.new_context(
                    user_agent=user_agent,
                    java_script_enabled=True,
                    ignore_https_errors=False,
                    viewport={'width': 1280, 'height': 800},
                )
                page = context.new_page()
                page.set_default_timeout(timeout_ms)

                def handle_route(route) -> None:
                    req = route.request
                    if req.resource_type in ('media', 'font'):
                        route.abort()
                        return
                    if req.is_navigation_request() and req.url.startswith(('http://', 'https://')):
                        try:
                            validate_public_host(req.url, resolve_dns=True)
                        except SSRFBlockedError:
                            logger.warning('Blocked navigation/redirect to non-public host: %s', req.url)
                            route.abort()
                            return
                    route.continue_()

                page.route('**/*', handle_route)

                try:
                    response = page.goto(url, wait_until='domcontentloaded', timeout=timeout_ms)
                except PlaywrightTimeoutError as exc:
                    raise FetchTimeoutError(
                        f'Timed out after {timeout_ms}ms while loading "{url}".'
                    ) from exc
                except PlaywrightError as exc:
                    msg = str(exc)
                    if 'ERR_FAILED' in msg or 'ERR_ABORTED' in msg:
                        raise SSRFBlockedError(
                            'Navigation was blocked because it targeted a restricted or unreachable host.'
                        ) from exc
                    raise FetchFailedError(f'Browser navigation failed: {msg}') from exc

                if response is None:
                    raise FetchFailedError(f'No HTTP response received from "{url}".')

                status_code = response.status
                headers = {k.lower(): v for k, v in response.headers.items()}
                content_type = headers.get('content-type', '')

                if content_type and not any(
                    ct in content_type.lower() for ct in ('text/html', 'application/xhtml+xml')
                ):
                    raise UnsupportedContentError(
                        f'Unsupported content type "{content_type}". Only HTML pages are supported.'
                    )

                # Allow dynamic JS content to settle briefly without failing on long-polling sockets.
                try:
                    page.wait_for_load_state('networkidle', timeout=min(5000, timeout_ms))
                except PlaywrightTimeoutError:
                    logger.debug('networkidle wait timed out for %s; proceeding with DOM.', url)

                final_url = page.url
                if final_url.startswith(('http://', 'https://')):
                    validate_public_host(final_url, resolve_dns=True)

                html = page.content()
                if len(html.encode('utf-8')) > max_bytes:
                    raise UnsupportedContentError(
                        f'Page HTML exceeds maximum allowed size ({max_bytes} bytes).'
                    )

                title_lower = (page.title() or '').lower()
                gate_reason = _detect_access_gate(status_code, html.lower()[:15000], title_lower)
                if gate_reason:
                    raise AccessRestrictedError(gate_reason)

                if status_code >= 400:
                    raise FetchFailedError(
                        f'Target website returned HTTP status {status_code}.'
                    )

                dom_telemetry = page.evaluate(
                    """() => {
                        const mainEl = document.querySelector('main, article, [role="main"]');
                        return {
                            has_main_landmark: Boolean(mainEl),
                            heading_count: document.querySelectorAll('h1,h2,h3,h4,h5,h6').length,
                            paragraph_count: document.querySelectorAll('p').length,
                            link_count: document.querySelectorAll('a[href]').length,
                            image_count: document.querySelectorAll('img').length,
                            table_count: document.querySelectorAll('table').length,
                            script_count: document.querySelectorAll('script').length,
                            rendered_text_length: (document.body?.innerText || '').trim().length,
                            document_lang: document.documentElement?.lang || null
                        };
                    }"""
                )

                return BrowserFetchResult(
                    requested_url=url,
                    final_url=final_url,
                    status_code=status_code,
                    content_type=content_type,
                    html=html,
                    dom_telemetry=dom_telemetry or {},
                )
            finally:
                browser.close()
    except (
        AccessRestrictedError,
        FetchFailedError,
        FetchTimeoutError,
        SSRFBlockedError,
        UnsupportedContentError,
    ):
        raise
    except Exception as exc:
        logger.exception('Unexpected Playwright error while fetching %s', url)
        raise FetchFailedError(f'Unexpected browser error: {exc}') from exc
