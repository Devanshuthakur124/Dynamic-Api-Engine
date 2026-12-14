"""Unit tests for URL validation, SSRF protection, and HTML DOM parsing."""

import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

from agents.adapter import PlaywrightDOMAgentAdapter, get_agent_adapter
from extractor.browser import _configure_browser_env
from extractor.exceptions import InvalidURLError, RobotsDisallowedError, SSRFBlockedError
from extractor.parser import parse_html_content
from extractor.validators import check_robots_txt, normalize_url, validate_public_host


class URLValidatorAndSSRFTests(SimpleTestCase):
    def test_normalize_valid_url(self):
        self.assertEqual(
            normalize_url('  HTTPS://Example.COM/path#frag  '),
            'https://example.com/path',
        )

    def test_rejects_unsupported_schemes(self):
        for bad in ('file:///etc/passwd', 'ftp://example.com', 'javascript:alert(1)', ''):
            with self.assertRaises(InvalidURLError):
                normalize_url(bad)

    def test_blocks_localhost_and_private_ips(self):
        blocked = [
            'http://localhost:8000/',
            'http://127.0.0.1/',
            'http://10.0.0.1/',
            'http://172.16.0.5/',
            'http://192.168.1.10/',
            'http://169.254.169.254/latest/meta-data/',
            'http://metadata.google.internal/',
            'http://service.internal/',
        ]
        for url in blocked:
            with self.assertRaises(SSRFBlockedError, msg=f'Expected SSRF block for {url}'):
                validate_public_host(url, resolve_dns=False)

    @patch('extractor.validators.socket.getaddrinfo')
    def test_blocks_dns_resolving_to_private_ip(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = [
            (2, 1, 6, '', ('10.20.30.40', 80)),
        ]
        with self.assertRaises(SSRFBlockedError):
            validate_public_host('https://sneaky.example.com/', resolve_dns=True)

    @patch('extractor.validators.requests.get')
    def test_respects_robots_txt_disallow(self, mock_get):
        resp = MagicMock()
        resp.status_code = 200
        resp.text = 'User-agent: *\nDisallow: /private/\n'
        mock_get.return_value = resp

        with self.assertRaises(RobotsDisallowedError):
            check_robots_txt('https://example.com/private/secret')


class HTMLParserTests(SimpleTestCase):
    def test_parse_html_content_extracts_structured_data(self):
        html = """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <title>Test Page Title</title>
            <meta name="description" content="A clean test description.">
            <meta property="og:title" content="OG Title">
            <script type="application/ld+json">{"@type": "WebPage"}</script>
        </head>
        <body>
            <main>
                <h1>Main Heading</h1>
                <h2>Sub Heading</h2>
                <p>This is a meaningful paragraph with enough text to be extracted cleanly.</p>
                <a href="/about">About Us</a>
                <a href="https://other.org/docs">External Docs</a>
                <img src="/static/logo.png" alt="Site Logo">
                <table>
                    <thead><tr><th>Name</th><th>Role</th></tr></thead>
                    <tbody><tr><td>Ada</td><td>Engineer</td></tr></tbody>
                </table>
            </main>
            <script>console.log("noise");</script>
        </body>
        </html>
        """
        result = parse_html_content(html, base_url='https://example.com/')

        self.assertEqual(result['title'], 'Test Page Title')
        self.assertEqual(result['description'], 'A clean test description.')
        self.assertEqual(len(result['headings']), 2)
        self.assertEqual(result['headings'][0], {'level': 'h1', 'text': 'Main Heading'})
        self.assertEqual(len(result['paragraphs']), 1)
        self.assertEqual(len(result['links']), 2)
        self.assertEqual(result['links'][0]['type'], 'internal')
        self.assertEqual(result['links'][0]['url'], 'https://example.com/about')
        self.assertEqual(result['links'][1]['type'], 'external')
        self.assertEqual(result['images'][0]['src'], 'https://example.com/static/logo.png')
        self.assertEqual(result['images'][0]['alt'], 'Site Logo')
        self.assertEqual(result['tables'][0]['headers'], ['Name', 'Role'])
        self.assertEqual(result['tables'][0]['rows'], [['Ada', 'Engineer']])
        self.assertIn('WebPage', result['metadata']['json_ld_types'])
        self.assertEqual(result['dom_analysis']['primary_region'], 'main_landmark')


class AgentAdapterTests(SimpleTestCase):
    def test_defaults_to_playwright_fallback_when_unconfigured(self):
        adapter = get_agent_adapter()
        self.assertIsInstance(adapter, PlaywrightDOMAgentAdapter)


class BrowserEnvConfigTests(SimpleTestCase):
    def test_configure_browser_env_uses_local_dir_when_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            browsers_dir = Path(tmp) / '.playwright-browsers'
            browsers_dir.mkdir()
            with override_settings(BASE_DIR=Path(tmp)):
                with patch.dict(os.environ, {}, clear=False):
                    os.environ.pop('PLAYWRIGHT_BROWSERS_PATH', None)
                    _configure_browser_env()
                    self.assertEqual(os.environ.get('PLAYWRIGHT_BROWSERS_PATH'), str(browsers_dir))

    def test_configure_browser_env_preserves_explicit_env_var(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '.playwright-browsers').mkdir()
            with override_settings(BASE_DIR=Path(tmp)):
                with patch.dict(os.environ, {'PLAYWRIGHT_BROWSERS_PATH': '/ms-playwright'}, clear=False):
                    _configure_browser_env()
                    self.assertEqual(os.environ.get('PLAYWRIGHT_BROWSERS_PATH'), '/ms-playwright')
