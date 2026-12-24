/* ============================================================================
   ZeeCMS Shared UI Utilities (window.CmsUI)
   Provides: escapeHtml, copyText, apiFetch, toast, confirm, and multi-file dropzone.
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
      if (btn) {
        var orig = btn.innerHTML;
        btn.innerHTML = feedbackHtml || '<i class="bi bi-check2 text-success"></i> Copied';
        setTimeout(function () { btn.innerHTML = orig; }, 1400);
      }
      toast('Link copied to clipboard.', 'success');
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

  function toast(message, type) {
    var container = document.getElementById('cmsToastContainer');
    if (!container || !window.bootstrap) return;
    var variant = ({ success: 'text-bg-success', danger: 'text-bg-danger', error: 'text-bg-danger', warning: 'text-bg-warning' })[type] || 'text-bg-dark';
    var el = document.createElement('div');
    el.className = 'toast align-items-center border-0 ' + variant;
    el.setAttribute('role', 'status');
    el.innerHTML = '<div class="d-flex"><div class="toast-body small">' + escapeHtml(message) + '</div><button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button></div>';
    container.appendChild(el);
    var instance = new bootstrap.Toast(el, { delay: 3200 });
    el.addEventListener('hidden.bs.toast', function () { el.remove(); });
    instance.show();
  }

  function confirmModal(opts) {
    var modalEl = document.getElementById('cmsConfirmModal');
    if (!modalEl || !window.bootstrap) {
      if (window.confirm(opts.body || 'Are you sure?')) opts.onConfirm();
      return;
    }
    modalEl.querySelector('#cmsConfirmTitle').textContent = opts.title || 'Confirm Action';
    modalEl.querySelector('#cmsConfirmBody').textContent = opts.body || 'Are you sure you want to continue?';
    var okBtn = modalEl.querySelector('#cmsConfirmOkBtn');
    okBtn.textContent = opts.confirmLabel || 'Confirm';
    var bsModal = bootstrap.Modal.getOrCreateInstance(modalEl);
    var handler = function () {
      okBtn.removeEventListener('click', handler);
      bsModal.hide();
      if (typeof opts.onConfirm === 'function') opts.onConfirm();
    };
    okBtn.onclick = handler;
    bsModal.show();
  }

  // Intercept any form with data-confirm="Message" to show clean Bootstrap modal
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!form || !form.dataset || !form.dataset.confirm || form.dataset.confirmed === '1') return;
    e.preventDefault();
    confirmModal({
      title: form.dataset.confirmTitle || 'Please Confirm',
      body: form.dataset.confirm,
      confirmLabel: form.dataset.confirmLabel || 'Delete',
      onConfirm: function () {
        form.dataset.confirmed = '1';
        form.submit();
      }
    });
  });

  // Back to Top button
  document.addEventListener('DOMContentLoaded', function () {
    var backBtn = document.getElementById('backToTopBtn');
    if (backBtn) {
      window.addEventListener('scroll', function () {
        backBtn.classList.toggle('d-none', window.scrollY < 320);
      });
      backBtn.addEventListener('click', function () {
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }

    // News Ticker Pause / Play toggle
    var tickerBtn = document.getElementById('tickerToggleBtn');
    var tickerVp = document.getElementById('newsTickerViewport');
    if (tickerBtn && tickerVp) {
      tickerBtn.addEventListener('click', function () {
        var paused = tickerVp.classList.toggle('is-paused');
        tickerBtn.setAttribute('aria-pressed', paused ? 'true' : 'false');
        tickerBtn.setAttribute('aria-label', paused ? 'Resume ticker' : 'Pause ticker');
        tickerBtn.innerHTML = paused ? '<i class="bi bi-play-fill"></i>' : '<i class="bi bi-pause-fill"></i>';
      });
    }
  });

  return { escapeHtml: escapeHtml, copyText: copyText, apiFetch: apiFetch, toast: toast, confirm: confirmModal };
})();
