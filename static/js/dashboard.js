(() => {
  const htmlEl = document.documentElement;
  const themeToggle = document.getElementById('themeToggle');
  const themeIcon = document.getElementById('themeIcon');
  const themeLabel = document.getElementById('themeLabel');

  const extractForm = document.getElementById('extractForm');
  const urlInput = document.getElementById('urlInput');
  const forceRefresh = document.getElementById('forceRefresh');
  const extractBtn = document.getElementById('extractBtn');
  const btnSpinner = document.getElementById('btnSpinner');
  const btnText = document.getElementById('btnText');

  const statusBanner = document.getElementById('statusBanner');
  const statusText = document.getElementById('statusText');

  const endpointCard = document.getElementById('endpointCard');
  const apiEndpointUrl = document.getElementById('apiEndpointUrl');
  const copyApiBtn = document.getElementById('copyApiBtn');
  const openApiLink = document.getElementById('openApiLink');
  const resultStatusPill = document.getElementById('resultStatusPill');
  const metaStrip = document.getElementById('metaStrip');

  const resultsCard = document.getElementById('resultsCard');
  const previewTitle = document.getElementById('previewTitle');
  const previewDesc = document.getElementById('previewDesc');
  const metricsGrid = document.getElementById('metricsGrid');
  const headingsCount = document.getElementById('headingsCount');
  const headingsList = document.getElementById('headingsList');
  const paragraphsCount = document.getElementById('paragraphsCount');
  const paragraphsList = document.getElementById('paragraphsList');
  const linksCount = document.getElementById('linksCount');
  const linksList = document.getElementById('linksList');
  const imagesCount = document.getElementById('imagesCount');
  const imagesList = document.getElementById('imagesList');
  const tablesCount = document.getElementById('tablesCount');
  const tablesList = document.getElementById('tablesList');
  const jsonOutput = document.getElementById('jsonOutput');
  const copyJsonBtn = document.getElementById('copyJsonBtn');

  const historyList = document.getElementById('historyList');
  const refreshHistoryBtn = document.getElementById('refreshHistoryBtn');

  let currentPayload = null;

  // Theme management
  function applyTheme(theme) {
    htmlEl.setAttribute('data-theme', theme);
    localStorage.setItem('dae_theme', theme);
    if (theme === 'dark') {
      themeIcon.textContent = '☀️';
      themeLabel.textContent = 'Light';
    } else {
      themeIcon.textContent = '🌙';
      themeLabel.textContent = 'Dark';
    }
  }

  applyTheme(localStorage.getItem('dae_theme') || 'dark');
  themeToggle.addEventListener('click', () => {
    const next = htmlEl.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    applyTheme(next);
  });

  // Quick example chips
  document.querySelectorAll('.chip[data-url]').forEach((chip) => {
    chip.addEventListener('click', () => {
      urlInput.value = chip.dataset.url;
      urlInput.focus();
    });
  });

  // Tabs
  document.querySelectorAll('.tab[data-tab]').forEach((tab) => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach((t) => t.classList.remove('active'));
      tab.classList.add('active');
      const target = tab.dataset.tab;
      document.getElementById('previewPane').hidden = target !== 'preview';
      document.getElementById('jsonPane').hidden = target !== 'json';
    });
  });

  function setStatus(state, message) {
    statusBanner.className = `status-banner status-${state}`;
    statusText.textContent = message;
  }

  function setLoading(isLoading) {
    extractBtn.disabled = isLoading;
    btnSpinner.hidden = !isLoading;
    btnText.textContent = isLoading ? 'Analyzing...' : 'Extract Data';
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  function getCookie(name) {
    const prefix = `${name}=`;
    const parts = document.cookie ? document.cookie.split(';') : [];
    for (const part of parts) {
      const trimmed = part.trim();
      if (trimmed.startsWith(prefix)) {
        return decodeURIComponent(trimmed.slice(prefix.length));
      }
    }
    return '';
  }

  function syntaxHighlightJson(obj) {
    const json = escapeHtml(JSON.stringify(obj, null, 2));
    return json.replace(
      /("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g,
      (match) => {
        let cls = 'json-number';
        if (/^"/.test(match)) {
          cls = /:$/.test(match) ? 'json-key' : 'json-string';
        } else if (/true|false/.test(match)) {
          cls = 'json-boolean';
        } else if (/null/.test(match)) {
          cls = 'json-null';
        }
        return `<span class="${cls}">${match}</span>`;
      }
    );
  }

  function renderExtraction(payload) {
    currentPayload = payload;
    endpointCard.hidden = false;
    resultsCard.hidden = false;

    const fullApiUrl = payload.api_url || `${window.location.origin}${payload.api_endpoint}`;
    apiEndpointUrl.textContent = fullApiUrl;
    openApiLink.href = payload.api_endpoint;
    resultStatusPill.textContent = payload.status || 'success';

    metaStrip.innerHTML = `
      <span>ID: <code>${escapeHtml(payload.id)}</code></span>
      <span>Mode: <strong>${escapeHtml(payload.execution_mode || 'playwright_fallback')}</strong></span>
      <span>Duration: <strong>${payload.processing_time_ms ?? '—'} ms</strong></span>
      ${payload.cached ? '<span>Source: <strong>Cached</strong></span>' : ''}
    `;

    const data = payload.data || {};
    previewTitle.textContent = data.title || '(No title detected)';
    previewDesc.textContent = data.description || '(No meta description detected)';

    const headings = data.headings || [];
    const paragraphs = data.paragraphs || [];
    const links = data.links || [];
    const images = data.images || [];
    const tables = data.tables || [];
    const wordCount = data.dom_analysis?.word_count ?? 0;

    metricsGrid.innerHTML = [
      ['Headings', headings.length],
      ['Paragraphs', paragraphs.length],
      ['Links', links.length],
      ['Images', images.length],
      ['Tables', tables.length],
      ['Words', wordCount],
    ]
      .map(
        ([label, val]) =>
          `<div class="metric-box"><div class="metric-val">${val}</div><div class="metric-lbl">${label}</div></div>`
      )
      .join('');

    headingsCount.textContent = headings.length;
    headingsList.innerHTML = headings.length
      ? headings.map((h) => `<li><strong>${escapeHtml(h.level.toUpperCase())}:</strong> ${escapeHtml(h.text)}</li>`).join('')
      : '<li class="muted">No headings found.</li>';

    paragraphsCount.textContent = paragraphs.length;
    paragraphsList.innerHTML = paragraphs.length
      ? paragraphs.map((p) => `<p>${escapeHtml(p)}</p>`).join('')
      : '<p class="muted">No paragraphs found.</p>';

    linksCount.textContent = links.length;
    linksList.innerHTML = links.length
      ? links
          .slice(0, 60)
          .map(
            (l) =>
              `<li>[${escapeHtml(l.type)}] <a href="${escapeHtml(l.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(l.text || l.url)}</a></li>`
          )
          .join('')
      : '<li class="muted">No links found.</li>';

    imagesCount.textContent = images.length;
    imagesList.innerHTML = images.length
      ? images
          .slice(0, 40)
          .map((img) => `<li><code>${escapeHtml(img.src)}</code> — ${escapeHtml(img.alt || 'no alt')}</li>`)
          .join('')
      : '<li class="muted">No images found.</li>';

    tablesCount.textContent = tables.length;
    tablesList.innerHTML = tables.length
      ? tables
          .map(
            (t, idx) =>
              `<p class="muted">Table ${idx + 1}: ${t.headers?.length || 0} headers, ${t.rows?.length || 0} rows</p>`
          )
          .join('')
      : '<p class="muted">No tables found.</p>';

    jsonOutput.innerHTML = syntaxHighlightJson(payload);
  }

  async function loadHistory() {
    try {
      const resp = await fetch('/api/extractions/');
      if (!resp.ok) return;
      const items = await resp.json();
      if (!items.length) {
        historyList.innerHTML = '<p class="muted empty-state">No extractions yet.</p>';
        return;
      }

      historyList.innerHTML = items
        .map(
          (item) => `
          <div class="history-item" data-id="${escapeHtml(item.id)}">
            <div class="history-item-top">
              <div class="history-title">${escapeHtml(item.title || item.source_url)}</div>
              <button class="delete-btn" data-delete="${escapeHtml(item.id)}" title="Delete record" type="button">✕</button>
            </div>
            <div class="history-url">${escapeHtml(item.source_url)}</div>
            <div class="history-meta">
              <span class="${item.status === 'success' ? 'badge-ok' : 'badge-fail'}">${escapeHtml(item.status)}</span>
              <span>${new Date(item.created_at).toLocaleString()}</span>
            </div>
          </div>`
        )
        .join('');

      historyList.querySelectorAll('.history-item').forEach((el) => {
        el.addEventListener('click', async (e) => {
          if (e.target.dataset.delete) return;
          await loadExtractionById(el.dataset.id);
        });
      });

      historyList.querySelectorAll('.delete-btn').forEach((btn) => {
        btn.addEventListener('click', async (e) => {
          e.stopPropagation();
          await deleteExtraction(btn.dataset.delete);
        });
      });
    } catch (err) {
      console.error('Failed to load history:', err);
    }
  }

  async function loadExtractionById(id) {
    setStatus('processing', `Loading extraction ${id}...`);
    try {
      const resp = await fetch(`/api/extractions/${id}/`);
      const data = await resp.json();
      if (!resp.ok) {
        setStatus('error', data.detail || 'Could not load extraction.');
        return;
      }
      renderExtraction(data);
      setStatus('success', `Loaded extraction for ${data.source_url}`);
    } catch (err) {
      setStatus('error', `Network error: ${err.message}`);
    }
  }

  async function deleteExtraction(id) {
    try {
      const csrfToken = getCookie('csrftoken');
      const headers = csrfToken ? { 'X-CSRFToken': csrfToken } : {};
      const resp = await fetch(`/api/extractions/${id}/`, {
        method: 'DELETE',
        headers,
      });
      if (resp.ok) {
        if (currentPayload && currentPayload.id === id) {
          endpointCard.hidden = true;
          resultsCard.hidden = true;
          currentPayload = null;
        }
        await loadHistory();
        setStatus('idle', `Deleted extraction ${id}.`);
      }
    } catch (err) {
      setStatus('error', `Failed to delete record: ${err.message}`);
    }
  }

  extractForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const url = urlInput.value.trim();
    if (!url) {
      setStatus('error', 'Please enter a valid http:// or https:// URL.');
      return;
    }

    setLoading(true);
    setStatus('processing', 'Validating URL, navigating with Playwright, and analyzing DOM...');

    try {
      const csrfToken = getCookie('csrftoken');
      const headers = { 'Content-Type': 'application/json' };
      if (csrfToken) {
        headers['X-CSRFToken'] = csrfToken;
      }
      const resp = await fetch('/api/extract/', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          url,
          force_refresh: forceRefresh.checked,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        setStatus('error', data.detail || `Extraction failed (${data.error_code || resp.status}).`);
        return;
      }

      renderExtraction(data);
      setStatus(
        'success',
        data.cached
          ? `Returned cached API result for ${data.source_url}.`
          : `Extraction complete! Dynamic API endpoint generated at ${data.api_endpoint}.`
      );
      await loadHistory();
    } catch (err) {
      setStatus('error', `Request failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  });

  copyApiBtn.addEventListener('click', async () => {
    if (!apiEndpointUrl.textContent) return;
    await navigator.clipboard.writeText(apiEndpointUrl.textContent);
    const orig = copyApiBtn.textContent;
    copyApiBtn.textContent = 'Copied!';
    setTimeout(() => (copyApiBtn.textContent = orig), 1500);
  });

  copyJsonBtn.addEventListener('click', async () => {
    if (!currentPayload) return;
    await navigator.clipboard.writeText(JSON.stringify(currentPayload, null, 2));
    const orig = copyJsonBtn.textContent;
    copyJsonBtn.textContent = 'Copied!';
    setTimeout(() => (copyJsonBtn.textContent = orig), 1500);
  });

  refreshHistoryBtn.addEventListener('click', loadHistory);
  loadHistory();
})();
