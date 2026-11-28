"""URL validation, SSRF protection, and robots.txt compliance utilities."""

from __future__ import annotations

import ipaddress
import logging
import socket
from urllib.parse import urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import requests
from django.conf import settings

from .exceptions import InvalidURLError, RobotsDisallowedError, SSRFBlockedError

logger = logging.getLogger(__name__)

ALLOWED_SCHEMES = {'http', 'https'}
BLOCKED_HOSTNAMES = {
    'localhost',
    'localhost.localdomain',
    'ip6-localhost',
    'ip6-loopback',
    'metadata.google.internal',
    'metadata',
}
BLOCKED_SUFFIXES = ('.local', '.internal', '.localhost', '.lan', '.home', '.corp')


def is_ip_public(ip_str: str) -> bool:
    """Return True if the IP address is globally routable (not private/loopback/reserved)."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False

    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
        ip_obj = ip_obj.ipv4_mapped

    return not (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def normalize_url(raw_url: str) -> str:
    """Validate basic URL syntax and return a normalized URL string."""
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise InvalidURLError('A non-empty URL is required.')

    candidate = raw_url.strip()
    if len(candidate) > 2048:
        raise InvalidURLError('URL exceeds maximum allowed length of 2048 characters.')

    parsed = urlparse(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise InvalidURLError('Only http:// and https:// URLs are supported.')

    if not parsed.netloc or not parsed.hostname:
        raise InvalidURLError('URL must include a valid hostname.')

    if parsed.username or parsed.password:
        raise InvalidURLError('URLs containing embedded credentials are not permitted.')

    # Validate port if explicitly provided
    try:
        _ = parsed.port
    except ValueError as exc:
        raise InvalidURLError('URL contains an invalid port number.') from exc

    hostname = parsed.hostname.lower().rstrip('.')
    if not hostname:
        raise InvalidURLError('URL must include a valid hostname.')

    # Rebuild normalized URL without fragment
    netloc = hostname
    if parsed.port:
        netloc = f'{hostname}:{parsed.port}'

    path = parsed.path or '/'
    return urlunparse((scheme, netloc, path, parsed.params, parsed.query, ''))


def validate_public_host(url: str, resolve_dns: bool = True) -> list[str]:
    """Ensure the URL does not target localhost, private networks, or metadata endpoints.

    Returns a list of resolved public IP addresses when ``resolve_dns`` is True.
    """
    parsed = urlparse(url)
    hostname = (parsed.hostname or '').lower().rstrip('.')

    if not hostname:
        raise InvalidURLError('URL must include a valid hostname.')

    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(BLOCKED_SUFFIXES):
        raise SSRFBlockedError(
            f'Access to internal or restricted host "{hostname}" is blocked.'
        )

    # Direct IP literal check
    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if not is_ip_public(str(ip_obj)):
            raise SSRFBlockedError(
                f'Access to non-public IP address "{hostname}" is blocked.'
            )
        return [str(ip_obj)]

    if not resolve_dns:
        return []

    try:
        addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == 'https' else 80))
    except socket.gaierror as exc:
        raise InvalidURLError(f'Could not resolve hostname "{hostname}".') from exc

    resolved_ips: list[str] = []
    for _, _, _, _, sockaddr in addr_info:
        ip_str = sockaddr[0]
        if not is_ip_public(ip_str):
            raise SSRFBlockedError(
                f'Hostname "{hostname}" resolves to a non-public IP address ({ip_str}).'
            )
        if ip_str not in resolved_ips:
            resolved_ips.append(ip_str)

    if not resolved_ips:
        raise InvalidURLError(f'Hostname "{hostname}" did not resolve to any IP address.')

    return resolved_ips


def check_robots_txt(url: str, user_agent: str | None = None, timeout: int = 5) -> None:
    """Check robots.txt for the target URL and raise RobotsDisallowedError if disallowed."""
    if not getattr(settings, 'EXTRACTOR_RESPECT_ROBOTS', True):
        return

    ua = user_agent or getattr(settings, 'EXTRACTOR_USER_AGENT', 'DynamicAPIEngine/1.0')
    parsed = urlparse(url)
    robots_url = f'{parsed.scheme}://{parsed.netloc}/robots.txt'

    try:
        resp = requests.get(
            robots_url,
            headers={'User-Agent': ua},
            timeout=timeout,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        logger.debug('robots.txt fetch skipped for %s: %s', robots_url, exc)
        return

    if resp.status_code != 200:
        return

    parser = RobotFileParser()
    parser.parse(resp.text.splitlines())
    if not parser.can_fetch(ua, url):
        raise RobotsDisallowedError(
            f'Access to "{url}" is disallowed by the site\'s robots.txt policy.'
        )


def validate_target_url(raw_url: str, resolve_dns: bool = True, check_robots: bool = True) -> str:
    """Run full validation, SSRF checks, and optional robots.txt verification."""
    normalized = normalize_url(raw_url)
    validate_public_host(normalized, resolve_dns=resolve_dns)
    if check_robots:
        check_robots_txt(normalized)
    return normalized
