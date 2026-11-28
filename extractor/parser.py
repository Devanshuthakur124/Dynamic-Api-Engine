"""BeautifulSoup HTML parsing and intelligent structured DOM extraction."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

WHITESPACE_RE = re.compile(r'\s+')
NOISE_TAGS = ('script', 'style', 'noscript', 'svg', 'iframe')


def _clean_text(text: str | None) -> str:
    """Collapse internal whitespace and strip leading/trailing spaces."""
    if not text:
        return ''
    return WHITESPACE_RE.sub(' ', text).strip()


def _extract_meta(soup: BeautifulSoup) -> dict[str, Any]:
    """Extract standard, OpenGraph, Twitter, and JSON-LD metadata."""
    meta: dict[str, Any] = {
        'canonical_url': None,
        'language': None,
        'keywords': [],
        'author': None,
        'open_graph': {},
        'twitter': {},
        'json_ld_types': [],
    }

    html_tag = soup.find('html')
    if isinstance(html_tag, Tag) and html_tag.get('lang'):
        meta['language'] = _clean_text(str(html_tag.get('lang')))

    canonical = soup.find('link', rel=lambda v: v and 'canonical' in str(v).lower())
    if isinstance(canonical, Tag) and canonical.get('href'):
        meta['canonical_url'] = _clean_text(str(canonical.get('href')))

    for tag in soup.find_all('meta'):
        if not isinstance(tag, Tag):
            continue
        name = _clean_text(str(tag.get('name') or '')).lower()
        prop = _clean_text(str(tag.get('property') or '')).lower()
        content = _clean_text(str(tag.get('content') or ''))
        if not content:
            continue

        if name == 'keywords':
            meta['keywords'] = [k.strip() for k in content.split(',') if k.strip()]
        elif name == 'author':
            meta['author'] = content
        elif prop.startswith('og:'):
            meta['open_graph'][prop[3:]] = content
        elif name.startswith('twitter:') or prop.startswith('twitter:'):
            key = (name or prop).split(':', 1)[1]
            meta['twitter'][key] = content

    for ld_tag in soup.find_all('script', type='application/ld+json'):
        try:
            payload = json.loads(ld_tag.string or '')
        except (json.JSONDecodeError, TypeError):
            continue
        items = payload if isinstance(payload, list) else [payload]
        for item in items:
            if isinstance(item, dict) and item.get('@type'):
                meta['json_ld_types'].append(item['@type'])

    return meta


def _extract_headings(root: Tag, limit: int = 200) -> list[dict[str, str]]:
    """Extract H1-H6 headings in document order."""
    headings: list[dict[str, str]] = []
    for tag in root.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6']):
        text = _clean_text(tag.get_text(' ', strip=True))
        if not text:
            continue
        headings.append({'level': tag.name.lower(), 'text': text})
        if len(headings) >= limit:
            break
    return headings


def _extract_paragraphs(root: Tag, limit: int = 250) -> list[str]:
    """Extract meaningful, deduplicated paragraph text blocks."""
    paragraphs: list[str] = []
    seen: set[str] = set()
    for tag in root.find_all('p'):
        text = _clean_text(tag.get_text(' ', strip=True))
        if len(text) < 10 or text in seen:
            continue
        seen.add(text)
        paragraphs.append(text)
        if len(paragraphs) >= limit:
            break
    return paragraphs


def _extract_links(root: Tag, base_url: str, limit: int = 300) -> list[dict[str, str]]:
    """Extract and classify internal and external links."""
    base_host = (urlparse(base_url).hostname or '').lower()
    links: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for tag in root.find_all('a', href=True):
        href = _clean_text(str(tag.get('href')))
        if not href or href.startswith(('javascript:', 'mailto:', 'tel:', '#')):
            continue
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        if parsed.scheme not in ('http', 'https'):
            continue
        if absolute in seen_urls:
            continue
        seen_urls.add(absolute)

        link_host = (parsed.hostname or '').lower()
        link_type = 'internal' if link_host == base_host else 'external'
        links.append({
            'text': _clean_text(tag.get_text(' ', strip=True)),
            'url': absolute,
            'type': link_type,
        })
        if len(links) >= limit:
            break
    return links


def _extract_images(root: Tag, base_url: str, limit: int = 150) -> list[dict[str, str]]:
    """Extract image URLs and alt text."""
    images: list[dict[str, str]] = []
    seen_src: set[str] = set()

    for tag in root.find_all('img'):
        src = _clean_text(str(tag.get('src') or tag.get('data-src') or ''))
        if not src or src.startswith('data:'):
            continue
        absolute = urljoin(base_url, src)
        if absolute in seen_src:
            continue
        seen_src.add(absolute)
        images.append({
            'src': absolute,
            'alt': _clean_text(str(tag.get('alt') or '')),
        })
        if len(images) >= limit:
            break
    return images


def _extract_tables(root: Tag, limit: int = 25) -> list[dict[str, Any]]:
    """Extract HTML tables as structured headers and row lists."""
    tables: list[dict[str, Any]] = []
    for table in root.find_all('table'):
        headers: list[str] = []
        rows: list[list[str]] = []

        thead = table.find('thead')
        if thead:
            headers = [
                _clean_text(th.get_text(' ', strip=True))
                for th in thead.find_all(['th', 'td'])
            ]

        for tr in table.find_all('tr'):
            if thead and tr.find_parent('thead') is thead:
                continue
            cells = [_clean_text(c.get_text(' ', strip=True)) for c in tr.find_all(['th', 'td'])]
            if not any(cells):
                continue
            if not headers and tr.find('th') and not rows:
                headers = cells
                continue
            rows.append(cells)

        if headers or rows:
            tables.append({'headers': headers, 'rows': rows[:100]})
        if len(tables) >= limit:
            break
    return tables


def parse_html_content(
    html: str,
    base_url: str,
    dom_telemetry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse rendered HTML into a clean, structured JSON-serializable dictionary."""
    soup = BeautifulSoup(html, 'lxml')
    metadata = _extract_meta(soup)

    # Extract title and description before stripping noise tags
    title = ''
    if soup.title and soup.title.string:
        title = _clean_text(soup.title.string)
    if not title:
        title = metadata['open_graph'].get('title', '')

    description = ''
    desc_tag = soup.find('meta', attrs={'name': re.compile(r'^description$', re.I)})
    if isinstance(desc_tag, Tag) and desc_tag.get('content'):
        description = _clean_text(str(desc_tag.get('content')))
    if not description:
        description = metadata['open_graph'].get('description', '')

    for noise in soup.find_all(list(NOISE_TAGS)):
        noise.decompose()

    # Prefer semantic main content region if present and substantial
    body = soup.body or soup
    main_region = body.find(['main', 'article']) or body.find(attrs={'role': 'main'})
    content_root = body
    used_main_region = False
    if isinstance(main_region, Tag) and len(_clean_text(main_region.get_text())) >= 100:
        content_root = main_region
        used_main_region = True

    headings = _extract_headings(content_root)
    if not title and headings:
        title = headings[0]['text']

    paragraphs = _extract_paragraphs(content_root)
    links = _extract_links(body, base_url)
    images = _extract_images(body, base_url)
    tables = _extract_tables(content_root)

    word_count = len(_clean_text(content_root.get_text(' ', strip=True)).split())

    return {
        'title': title,
        'description': description,
        'headings': headings,
        'paragraphs': paragraphs,
        'links': links,
        'images': images,
        'tables': tables,
        'metadata': metadata,
        'dom_analysis': {
            'primary_region': 'main_landmark' if used_main_region else 'document_body',
            'word_count': word_count,
            'counts': {
                'headings': len(headings),
                'paragraphs': len(paragraphs),
                'internal_links': sum(1 for l in links if l['type'] == 'internal'),
                'external_links': sum(1 for l in links if l['type'] == 'external'),
                'images': len(images),
                'tables': len(tables),
            },
            'browser_telemetry': dom_telemetry or {},
        },
    }
