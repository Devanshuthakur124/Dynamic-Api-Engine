"""Custom exceptions for the Dynamic API Engine extractor."""


class ExtractionError(Exception):
    """Base exception for extraction failures."""

    code = 'extraction_error'
    http_status = 500


class InvalidURLError(ExtractionError):
    """Raised when the submitted URL is malformed or uses an unsupported scheme."""

    code = 'invalid_url'
    http_status = 400


class SSRFBlockedError(ExtractionError):
    """Raised when a URL resolves to a private, loopback, or restricted network."""

    code = 'ssrf_blocked'
    http_status = 403


class RobotsDisallowedError(ExtractionError):
    """Raised when robots.txt explicitly disallows access to the target URL."""

    code = 'robots_disallowed'
    http_status = 403


class AccessRestrictedError(ExtractionError):
    """Raised when a target page is gated by login, CAPTCHA, paywall, or 401/403."""

    code = 'access_restricted'
    http_status = 422


class UnsupportedContentError(ExtractionError):
    """Raised when the target URL does not return parseable HTML content."""

    code = 'unsupported_content'
    http_status = 415


class FetchTimeoutError(ExtractionError):
    """Raised when navigating to or loading the target URL times out."""

    code = 'timeout'
    http_status = 504


class FetchFailedError(ExtractionError):
    """Raised when the target URL cannot be reached or returns an HTTP error."""

    code = 'fetch_failed'
    http_status = 502
