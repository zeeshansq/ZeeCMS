/* ============================================================================
   ZeeCMS Offline Bootstrap Icon Autocomplete Picker
   Reads local bootstrap-icons.min.css once, caches all icon names in memory,
   and attaches a live substring-filtering dropdown with icon previews to every
   input[name="icon"] field. 100% offline.
   ============================================================================ */
(function () {
  'use strict';

  var iconCache = null;
  var loadingPromise = null;
  var dropdown = null;
  var activeInput = null;
  var activeItems = [];
  var activeIndex = -1;

  function findIconsCssUrl() {
    var links = document.querySelectorAll('link[rel="stylesheet"]');
    for (var i = 0; i < links.length; i++) {
      var href = links[i].getAttribute('href') || '';
      if (href.indexOf('bootstrap-icons') !== -1) return href;
    }
    return '/static/vendor/bootstrap-icons/bootstrap-icons.min.css';
  }

  function loadIcons() {
    if (iconCache) return Promise.resolve(iconCache);
    if (loadingPromise) return loadingPromise;
    loadingPromise = fetch(findIconsCssUrl())
      .then(function (r) { return r.ok ? r.text() : ''; })
      .then(function (css) {
        var re = /\.(bi-[a-z0-9-]+)::before/g;
        var seen = Object.create(null);
        var list = [];
        var m;
        while ((m = re.exec(css)) !== null) {
          if (!seen[m[1]]) {
            seen[m[1]] = true;
            list.push(m[1]);
          }
        }
        list.sort();
        iconCache = list;
        return list;
      })
      .catch(function () {
        iconCache = [];
        return iconCache;
      });
    return loadingPromise;
  }

  function ensureDropdown() {
    if (dropdown) return dropdown;
    dropdown = document.createElement('div');
    dropdown.id = 'cmsIconPickerDropdown';
    dropdown.className = 'cms-icon-picker-dropdown shadow';
    dropdown.setAttribute('role', 'listbox');
    dropdown.style.display = 'none';
    document.body.appendChild(dropdown);
    return dropdown;
  }

  function positionDropdown(input) {
    if (!dropdown || !input) return;
    var rect = input.getBoundingClientRect();
    dropdown.style.top = (rect.bottom + window.scrollY + 3) + 'px';
    dropdown.style.left = Math.max(8, Math.min(rect.left + window.scrollX, window.innerWidth + window.scrollX - 270)) + 'px';
    dropdown.style.minWidth = Math.max(rect.width, 240) + 'px';
  }

  function hideDropdown() {
    if (dropdown) dropdown.style.display = 'none';
    activeIndex = -1;
    activeItems = [];
  }

  function selectIcon(name) {
    if (!activeInput) return;
    activeInput.value = name;
    activeInput.dispatchEvent(new Event('input', { bubbles: true }));
    activeInput.dispatchEvent(new Event('change', { bubbles: true }));
    hideDropdown();
  }

  function highlight(idx) {
    if (!dropdown) return;
    var els = dropdown.querySelectorAll('.cms-icon-opt');
    if (!els.length) return;
    if (idx < 0) idx = els.length - 1;
    if (idx >= els.length) idx = 0;
    activeIndex = idx;
    els.forEach(function (el, i) {
      el.classList.toggle('is-active', i === idx);
      if (i === idx) el.scrollIntoView({ block: 'nearest' });
    });
  }

  function filterIcons(list, rawQuery) {
    var q = (rawQuery || '').trim().toLowerCase();
    if (!q) return list.slice(0, 24);
    var terms = q.split(/\s+/).filter(Boolean).map(function (t) {
      return t.indexOf('bi-') === 0 ? t.slice(3) : t;
    });
    var prefixMatches = [];
    var subMatches = [];
    for (var i = 0; i < list.length; i++) {
      var name = list[i];
      var bare = name.slice(3);
      var ok = true;
      for (var j = 0; j < terms.length; j++) {
        if (bare.indexOf(terms[j]) === -1) { ok = false; break; }
      }
      if (!ok) continue;
      if (terms.length === 1 && bare.indexOf(terms[0]) === 0) prefixMatches.push(name);
      else subMatches.push(name);
      if (prefixMatches.length + subMatches.length >= 40) break;
    }
    return prefixMatches.concat(subMatches).slice(0, 24);
  }

  function renderSuggestions(input) {
    activeInput = input;
    loadIcons().then(function (list) {
      if (activeInput !== input) return;
      var dd = ensureDropdown();
      var matches = filterIcons(list, input.value);
      activeItems = matches;
      activeIndex = -1;
      dd.innerHTML = '';
      if (!matches.length) {
        var empty = document.createElement('div');
        empty.className = 'text-muted small px-3 py-2';
        empty.textContent = 'No matching Bootstrap icons found.';
        dd.appendChild(empty);
      } else {
        matches.forEach(function (name, idx) {
          var btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'cms-icon-opt';
          btn.setAttribute('role', 'option');
          var icon = document.createElement('i');
          icon.className = 'bi ' + name + ' cms-icon-opt-glyph';
          var label = document.createElement('span');
          label.className = 'text-truncate';
          label.textContent = name;
          btn.appendChild(icon);
          btn.appendChild(label);
          btn.addEventListener('mousedown', function (e) {
            e.preventDefault();
            selectIcon(name);
          });
          btn.addEventListener('mouseenter', function () { highlight(idx); });
          dd.appendChild(btn);
        });
      }
      positionDropdown(input);
      dd.style.display = 'block';
    });
  }

  function isIconInput(el) {
    return el && el.tagName === 'INPUT' && el.name === 'icon';
  }

  document.addEventListener('focusin', function (e) {
    if (!isIconInput(e.target)) return;
    e.target.setAttribute('autocomplete', 'off');
    renderSuggestions(e.target);
  });

  document.addEventListener('input', function (e) {
    if (!isIconInput(e.target)) return;
    renderSuggestions(e.target);
  });

  document.addEventListener('keydown', function (e) {
    if (!isIconInput(e.target) || !dropdown || dropdown.style.display === 'none') return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      highlight(activeIndex + 1);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      highlight(activeIndex - 1);
    } else if (e.key === 'Enter' && activeIndex >= 0 && activeItems[activeIndex]) {
      e.preventDefault();
      selectIcon(activeItems[activeIndex]);
    } else if (e.key === 'Escape') {
      hideDropdown();
    }
  });

  document.addEventListener('mousedown', function (e) {
    if (!dropdown || dropdown.style.display === 'none') return;
    if (e.target === activeInput || dropdown.contains(e.target)) return;
    hideDropdown();
  });

  window.addEventListener('scroll', function () {
    if (dropdown && dropdown.style.display !== 'none' && activeInput) {
      positionDropdown(activeInput);
    }
  }, true);
  window.addEventListener('resize', function () {
    if (dropdown && dropdown.style.display !== 'none' && activeInput) {
      positionDropdown(activeInput);
    }
  });
})();
