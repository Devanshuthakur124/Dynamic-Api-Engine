# Dynamic API Engine

**Dynamic API Engine** is an AI-assisted website data extraction and dynamic REST API generator built with **Python**, **Django**, **Django REST Framework (DRF)**, **Playwright**, **BeautifulSoup**, and **SQLite**.

Submit any publicly accessible website URL, analyze its live DOM structure, convert the extracted content into clean structured JSON, and immediately access the result through a unique, persistent REST API endpoint.

---

## Architecture

```text
d:\Api Engine\
├── core/                 # Django project settings, root URLs, WSGI/ASGI
├── extractor/            # URL/SSRF validators, Playwright browser runner, BeautifulSoup DOM parser, models, services
├── agents/               # Modular Antigravity agent adapter + Playwright DOM fallback
├── api/                  # DRF serializers, views, and /api/ routing
├── templates/            # Responsive dashboard HTML template
├── static/               # Dashboard CSS (dark/light themes) and JS client
├── requirements.txt      # Python dependencies
└── .env.example          # Environment variable template
```

### Agent Execution Model
- **`agents/adapter.py`** defines `BaseAgentAdapter` with:
  - `AntigravityAgentAdapter`: Dispatches extraction to an external Antigravity API when `ANTIGRAVITY_API_URL` and `ANTIGRAVITY_API_KEY` are configured.
  - `PlaywrightDOMAgentAdapter`: Transparently executes headless Chromium navigation, live DOM telemetry inspection, and BeautifulSoup semantic extraction when external Antigravity API credentials are not configured (`execution_mode: "playwright_fallback"`).

---

## Security & Error Handling

- **URL Validation**: Enforces `http://` and `https://` schemes, rejects embedded credentials, and normalizes URLs.
- **SSRF Protection**: Blocks `localhost`, `.local`/`.internal` hostnames, loopback/private/link-local/metadata IPs (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `::1`), and validates DNS resolution and Playwright navigation/redirect targets.
- **Robots & Access Policies**: Checks `robots.txt` (`EXTRACTOR_RESPECT_ROBOTS=True`), refuses to bypass login walls, CAPTCHAs, or anti-bot gates (`401`/`403`/challenge pages), and enforces content-size and timeout limits.
- **Duplicate Caching & Throttling**: Reuses previous successful extractions for the same normalized URL unless `force_refresh: true` is passed, and applies DRF rate throttling (`anon` and `extract` scopes).

---

## Installation & Execution

1. **Create and activate a virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies and Playwright Chromium**:
   ```powershell
   pip install -r requirements.txt
   playwright install chromium
   ```

3. **Configure environment (optional)**:
   ```powershell
   Copy-Item .env.example .env
   ```

4. **Apply database migrations**:
   ```powershell
   python manage.py migrate
   ```

5. **Run the development server**:
   ```powershell
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser.

---

## API Documentation

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/extract/` | Submit a URL for extraction |
| `GET` | `/api/extractions/` | Retrieve extraction history |
| `GET` | `/api/extractions/{id}/` | Retrieve extracted JSON for an extraction ID |
| `DELETE` | `/api/extractions/{id}/` | Delete an extraction record |

### Sample Request: `POST /api/extract/`

```json
{
  "url": "https://example.com",
  "force_refresh": false
}
```

### Sample Response (`201 Created` or `200 OK` if cached)

```json
{
  "id": "b7f9c7c0-7a91-4d8e-9b2a-1a2b3c4d5e6f",
  "status": "success",
  "source_url": "https://example.com/",
  "final_url": "https://example.com/",
  "http_status_code": 200,
  "api_endpoint": "/api/extractions/b7f9c7c0-7a91-4d8e-9b2a-1a2b3c4d5e6f/",
  "api_url": "http://127.0.0.1:8000/api/extractions/b7f9c7c0-7a91-4d8e-9b2a-1a2b3c4d5e6f/",
  "execution_mode": "playwright_fallback",
  "processing_time_ms": 1142,
  "created_at": "2026-11-28T16:30:00Z",
  "cached": false,
  "data": {
    "title": "Example Domain",
    "description": "",
    "headings": [
      { "level": "h1", "text": "Example Domain" }
    ],
    "paragraphs": [
      "This domain is for use in illustrative examples in documents."
    ],
    "links": [
      {
        "text": "More information...",
        "url": "https://www.iana.org/domains/example",
        "type": "external"
      }
    ],
    "images": [],
    "tables": [],
    "metadata": {
      "canonical_url": null,
      "language": null,
      "keywords": [],
      "author": null,
      "open_graph": {},
      "twitter": {},
      "json_ld_types": []
    },
    "dom_analysis": {
      "primary_region": "document_body",
      "word_count": 28,
      "counts": {
        "headings": 1,
        "paragraphs": 2,
        "internal_links": 0,
        "external_links": 1,
        "images": 0,
        "tables": 0
      },
      "browser_telemetry": {}
    }
  }
}
```

---

## Running Tests

```powershell
python manage.py test
```

---

## Deploying on Render

Playwright requires Chromium binaries **and** Linux system shared libraries (`libnss3`, `libgbm1`, etc.), which Render's native Python runtime cannot install via `apt-get`. Deploy using the included `Dockerfile`:

1. Create or update your Render Web Service with **Runtime: Docker** (Render will use [Dockerfile](Dockerfile) automatically).
2. Set environment variables as needed (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, etc.).
3. Deploy — the Docker build installs `requirements.txt`, `playwright install --with-deps chromium --only-shell`, and static assets via WhiteNoise, and the container starts with `migrate` + `gunicorn`.
