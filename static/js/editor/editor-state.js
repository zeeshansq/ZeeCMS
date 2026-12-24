/* ============================================================================
   ZeeCMS Visual Editor State Store (window.CmsEditorState)
   Single source of truth for page status, dirty tracking, saving state,
   file-store modal mode, and active replacement targets.
   ============================================================================ */

window.CmsEditorState = (function () {
  'use strict';

  var state = {
    pageStatus: 'draft',
    isDirty: false,
    isSaving: false,
    lastSavedAt: null,
    activeFileType: 'all',
    replaceTargetImg: null,
    attachTargetLink: null,
  };

  var listeners = [];

  function notify() {
    var snapshot = Object.assign({}, state);
    listeners.forEach(function (fn) {
      try { fn(snapshot); } catch (_) {}
    });
  }

  return {
    get: function (key) {
      return key ? state[key] : Object.assign({}, state);
    },
    set: function (patch) {
      Object.assign(state, patch);
      notify();
    },
    subscribe: function (fn) {
      listeners.push(fn);
      return function () {
        listeners = listeners.filter(function (l) { return l !== fn; });
      };
    },
    clearModalTargets: function () {
      state.replaceTargetImg = null;
      state.attachTargetLink = null;
      notify();
    },
    bindUnsavedGuard: function () {
      window.addEventListener('beforeunload', function (e) {
        if (state.isDirty && !state.isSaving) {
          e.preventDefault();
          e.returnValue = '';
        }
      });
    },
  };
})();
