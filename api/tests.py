"""API endpoint and end-to-end service tests for Dynamic API Engine."""

from unittest.mock import patch

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from extractor.browser import BrowserFetchResult
from extractor.models import ExtractionRecord


SAMPLE_HTML = """
<html lang="en">
<head>
  <title>Example Domain</title>
  <meta name="description" content="Example website description.">
</head>
<body>
  <main>
    <h1>Example Domain</h1>
    <p>This domain is for use in illustrative examples in documents.</p>
    <a href="https://www.iana.org/domains/example">More information...</a>
    <img src="https://example.com/banner.png" alt="Banner">
  </main>
</body>
</html>
"""


class DynamicAPIEngineTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_get_started_and_dashboard_render(self):
        home_resp = self.client.get('/')
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, 'Dynamic API Engine')
        self.assertContains(home_resp, 'hero-workflow.jpg')
        self.assertContains(home_resp, 'logo.jpg')

        dash_resp = self.client.get('/dashboard/')
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, 'Dynamic API Engine')
        self.assertContains(dash_resp, 'glass-card')
        self.assertContains(dash_resp, 'logo.jpg')
        self.assertIn('csrftoken', dash_resp.cookies)

    def test_ssrf_url_is_blocked_at_api_boundary(self):
        resp = self.client.post(
            '/api/extract/',
            {'url': 'http://127.0.0.1:8000/admin/'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.data['error_code'], 'ssrf_blocked')

    @patch('extractor.services.validate_target_url', return_value='https://example.com/')
    @patch('agents.adapter.fetch_rendered_page')
    def test_full_extract_cache_retrieve_delete_workflow(self, mock_fetch, _mock_validate):
        mock_fetch.return_value = BrowserFetchResult(
            requested_url='https://example.com/',
            final_url='https://example.com/',
            status_code=200,
            content_type='text/html; charset=utf-8',
            html=SAMPLE_HTML,
            dom_telemetry={'has_main_landmark': True, 'rendered_text_length': 120},
        )

        # 1. Extract URL
        create_resp = self.client.post(
            '/api/extract/',
            {'url': 'https://example.com'},
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        extraction_id = create_resp.data['id']
        self.assertEqual(create_resp.data['status'], 'success')
        self.assertEqual(create_resp.data['data']['title'], 'Example Domain')
        self.assertEqual(
            create_resp.data['api_endpoint'],
            f'/api/extractions/{extraction_id}/',
        )

        # 2. Duplicate request returns cached result without re-running Playwright
        dup_resp = self.client.post(
            '/api/extract/',
            {'url': 'https://example.com'},
            format='json',
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(dup_resp.data['cached'])
        self.assertEqual(dup_resp.data['id'], extraction_id)
        self.assertEqual(mock_fetch.call_count, 1)

        # 3. List extractions
        list_resp = self.client.get('/api/extractions/')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data), 1)

        # 4. Retrieve dynamic API endpoint
        detail_resp = self.client.get(f'/api/extractions/{extraction_id}/')
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data['source_url'], 'https://example.com/')
        self.assertEqual(detail_resp.data['data']['headings'][0]['text'], 'Example Domain')

        # 5. Delete extraction record
        del_resp = self.client.delete(f'/api/extractions/{extraction_id}/')
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(ExtractionRecord.objects.count(), 0)
