/* ============================================================================
   ZeeCMS Shared UI Utilities (window.CmsUI)
   Reused across Studio, File Store, and Visual Editor — zero duplication.
   ============================================================================ */

window.CmsUI = (function () {
  'use strict';

  function escapeHtml(str) {
    return String(str || '').replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  function copyText(text, btn, feedbackHtml) {
    var markCopied = function () {
      if (!btn) return;
      var orig = btn.innerHTML;
      btn.innerHTML = feedbackHtml || '<i class="bi bi-check2 text-success"></i> Copied';
      setTimeout(function () { btn.innerHTML = orig; }, 1400);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(markCopied).catch(function () {
        window.prompt('Copy this link:', text);
      });
    } else {
      window.prompt('Copy this link:', text);
    }
  }

  async function apiFetch(url, options) {
    var resp = await fetch(url, options);
    var ct = resp.headers.get('content-type') || '';
    var data = ct.includes('application/json') ? await resp.json() : null;
    if (!resp.ok) {
      var msg = (data && (data.error && (data.error.message || data.error))) || ('Request failed (HTTP ' + resp.status + ')');
      var err = new Error(msg);
      err.status = resp.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  return { escapeHtml: escapeHtml, copyText: copyText, apiFetch: apiFetch };
})();
