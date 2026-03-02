/* Admin Panel — JavaScript */

document.addEventListener('DOMContentLoaded', function () {

  /* ── Async submit buttons (loading state) ─────────────── */
  document.querySelectorAll('.admin-async-btn').forEach(function (btn) {
    var form = btn.closest('form');
    if (!form) return;
    form.addEventListener('submit', function () {
      var loadingText = btn.dataset.loading || 'Loading...';
      btn.classList.add('is-loading');
      btn.textContent = loadingText;
      btn.disabled = true;
    });
  });

  /* ── Confirm delete for custom sources ────────────────── */
  document.querySelectorAll('.custom-delete-form').forEach(function (form) {
    form.addEventListener('submit', function (evt) {
      if (!window.confirm('Delete this custom source?')) {
        evt.preventDefault();
      }
    });
  });

  /* ── Custom source feed test (AJAX) ───────────────────── */
  var customForm = document.getElementById('custom-source-form');
  var testBtn = document.querySelector('[data-custom-test-btn]');
  var output = document.querySelector('[data-custom-test-output]');

  if (customForm && testBtn && output) {
    var escapeHtml = function (text) {
      return String(text || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    };

    testBtn.addEventListener('click', async function () {
      var endpoint = testBtn.dataset.endpoint;
      if (!endpoint) return;

      testBtn.disabled = true;
      testBtn.textContent = 'Testing...';
      output.className = 'custom-test-result is-visible';
      output.textContent = 'Testing feeds...';

      try {
        var resp = await fetch(endpoint, {
          method: 'POST',
          body: new FormData(customForm),
        });

        var data = null;
        try { data = await resp.json(); } catch (_) { data = null; }

        if (!resp.ok) {
          var detail = (data && (data.detail || data.error)) || 'Feed test failed.';
          output.className = 'custom-test-result is-visible is-error';
          output.textContent = detail;
          return;
        }

        var html = '<div><strong>Fetched ' + Number(data.fetched || 0) + ' article(s).</strong></div>';
        var sample = Array.isArray(data.sample) ? data.sample : [];
        if (sample.length) {
          html += '<ul class="custom-test-list">';
          sample.forEach(function (item) {
            var title = escapeHtml(item.title || '(untitled)');
            var rawUrl = String(item.url || '');
            // Only allow http/https URLs to prevent javascript: XSS
            if (/^https?:\/\//i.test(rawUrl)) {
              var url = escapeHtml(rawUrl);
              html += '<li><a href="' + url + '" target="_blank" rel="noreferrer">' + title + '</a></li>';
            } else {
              html += '<li>' + title + '</li>';
            }
          });
          html += '</ul>';
        }
        output.className = 'custom-test-result is-visible is-success';
        output.innerHTML = html;
      } catch (err) {
        output.className = 'custom-test-result is-visible is-error';
        output.textContent = 'Feed test failed: ' + (err.message || String(err));
      } finally {
        testBtn.disabled = false;
        testBtn.textContent = 'Test Feed';
      }
    });
  }

});
