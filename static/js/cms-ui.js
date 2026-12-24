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

  function normalizeToastType(type) {
    var t = String(type || 'info').toLowerCase();
    if (t.indexOf('success') !== -1) return 'success';
    if (t.indexOf('error') !== -1 || t.indexOf('danger') !== -1) return 'danger';
    if (t.indexOf('warning') !== -1 || t.indexOf('warn') !== -1) return 'warning';
    return 'info';
  }

  function toast(message, type, customTitle) {
    var container = document.getElementById('cmsToastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'cmsToastContainer';
      container.className = 'cms-toast-container no-print';
      document.body.appendChild(container);
    }
    var kind = normalizeToastType(type);
    var meta = {
      success: { icon: 'bi-check-lg', title: 'Success' },
      danger:  { icon: 'bi-x-lg', title: 'Error' },
      warning: { icon: 'bi-exclamation-lg', title: 'Warning' },
      info:    { icon: 'bi-info-lg', title: 'Notice' }
    }[kind];
    var duration = kind === 'danger' ? 5200 : 3800;

    var el = document.createElement('div');
    el.className = 'cms-sweet-toast toast-' + kind;
    el.setAttribute('role', kind === 'danger' ? 'alert' : 'status');
    el.style.setProperty('--toast-duration', duration + 'ms');
    el.innerHTML =
      '<div class="cms-sweet-toast-icon"><i class="bi ' + meta.icon + '"></i></div>' +
      '<div class="cms-sweet-toast-body">' +
        '<div class="cms-sweet-toast-title">' + escapeHtml(customTitle || meta.title) + '</div>' +
        '<div class="cms-sweet-toast-msg">' + escapeHtml(message) + '</div>' +
      '</div>' +
      '<button type="button" class="cms-sweet-toast-close" aria-label="Close"><i class="bi bi-x-lg small"></i></button>' +
      '<div class="cms-sweet-toast-bar"></div>';

    container.appendChild(el);
    requestAnimationFrame(function () {
      requestAnimationFrame(function () { el.classList.add('is-show'); });
    });

    var remaining = duration;
    var startedAt = Date.now();
    var timer = null;
    var dismissed = false;

    function dismiss() {
      if (dismissed) return;
      dismissed = true;
      clearTimeout(timer);
      el.classList.remove('is-show');
      el.classList.add('is-hiding');
      setTimeout(function () { el.remove(); }, 280);
    }

    function startTimer() {
      startedAt = Date.now();
      timer = setTimeout(dismiss, remaining);
    }

    el.addEventListener('mouseenter', function () {
      clearTimeout(timer);
      remaining = Math.max(400, remaining - (Date.now() - startedAt));
    });
    el.addEventListener('mouseleave', function () {
      if (!dismissed) startTimer();
    });
    el.querySelector('.cms-sweet-toast-close').addEventListener('click', dismiss);
    startTimer();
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

  // Auto-display Django flash messages as Sweet-style floating toasts
  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('[data-cms-flash]').forEach(function (node) {
      toast(node.dataset.message || '', node.dataset.type || 'info');
      node.remove();
    });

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
