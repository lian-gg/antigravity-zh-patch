/* Antigravity 2.0 Simplified Chinese UI Runtime Translator (React-safe) */
(function initAntigravityZhI18n(globalObj) {
  'use strict';

  // Dictionary placeholder injected at build time (or passed in tests)
  var DICT = typeof __AGY_ZH_DICT__ !== 'undefined' ? __AGY_ZH_DICT__ : { exact: {}, patterns: [] };

  var STORAGE_KEY = 'agy_zh_ui_enabled';
  var SKIP_TAGS = {
    SCRIPT: 1,
    STYLE: 1,
    NOSCRIPT: 1,
    SVG: 1,
    PRE: 1,
    CODE: 1,
    TEXTAREA: 1,
    KBD: 1,
    TITLE: 0,
  };
  var PROTECTED_SELECTORS = [
    '[contenteditable="true"]',
    '[contenteditable=""]',
    '.xterm',
    '.monaco-editor',
    '.cm-editor',
    '.katex',
    '.katex-mathml',
    '[data-agy-no-translate="1"]',
  ].join(',');

  var MARKDOWN_SELECTORS = [
    '.prose',
    '.markdown-body',
    '[data-markdown="true"]',
    '[class*="markdown"]',
  ].join(',');

  var UI_CONTROL_SELECTORS = 'button, [role="button"], [role="menuitem"], [role="tab"], [role="option"], summary, label';
  var TRANSLATABLE_ATTRS = ['placeholder', 'title', 'aria-label'];
  var CJK_RE = /[\u4e00-\u9fff]/;

  function createTranslator(dict) {
    var exact = (dict && dict.exact) || {};
    var compiledPatterns = ((dict && dict.patterns) || []).map(function (p) {
      return { re: new RegExp(p.re), rep: p.rep };
    });

    function translateString(raw) {
      if (typeof raw !== 'string') return null;
      if (raw.length < 2 || raw.length > 260) return null;
      if (CJK_RE.test(raw)) return null;

      var trimmed = raw.trim();
      if (!trimmed || trimmed.length < 2) return null;

      var translated = Object.prototype.hasOwnProperty.call(exact, trimmed) ? exact[trimmed] : null;
      if (!translated) {
        for (var i = 0; i < compiledPatterns.length; i++) {
          var item = compiledPatterns[i];
          if (item.re.test(trimmed)) {
            translated = trimmed.replace(item.re, item.rep);
            break;
          }
        }
      }
      if (!translated || translated === trimmed) return null;

      // Preserve leading and trailing whitespace so inline React fragments never glue together
      var leadMatch = raw.match(/^\s*/);
      var trailMatch = raw.match(/\s*$/);
      var lead = leadMatch ? leadMatch[0] : '';
      var trail = trailMatch ? trailMatch[0] : '';
      return lead + translated + trail;
    }

    return {
      translateString: translateString,
    };
  }

  // Export for pure Node.js unit testing ONLY (Electron preload has both `module` and `window`!)
  if (typeof window === 'undefined' && typeof module !== 'undefined' && module.exports) {
    module.exports = { createTranslator: createTranslator };
    return;
  }

  // Browser / Electron preload guard
  if (typeof window === 'undefined' || typeof document === 'undefined') return;

  if (globalObj.__AGY_ZH_INITIALIZED__) return;
  globalObj.__AGY_ZH_INITIALIZED__ = true;

  var translator = createTranslator(DICT);
  var origTextMap = new WeakMap();
  var origAttrMap = new WeakMap();
  var enabled = true;

  try {
    var saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === '0') enabled = false;
  } catch (_e) {}

  function isProtectedElement(el) {
    if (!el || el.nodeType !== 1) return false;
    if (SKIP_TAGS[el.tagName]) return true;
    try {
      if (el.closest(PROTECTED_SELECTORS)) return true;
      // Inside markdown prose, only translate interactive UI controls (e.g. Copy button)
      if (el.closest(MARKDOWN_SELECTORS) && !el.closest(UI_CONTROL_SELECTORS)) {
        return true;
      }
    } catch (_e) {}
    return false;
  }

  function translateTextNode(node) {
    if (!node || node.nodeType !== 3) return;
    var parent = node.parentElement;
    if (!parent || isProtectedElement(parent)) return;

    var current = node.nodeValue;
    if (!current) return;

    if (!enabled) {
      if (origTextMap.has(node)) {
        var rec = origTextMap.get(node);
        if (current === rec.zh) {
          node.nodeValue = rec.en;
        }
        origTextMap.delete(node);
      }
      return;
    }

    var zh = translator.translateString(current);
    if (zh && zh !== current) {
      origTextMap.set(node, { en: current, zh: zh });
      node.nodeValue = zh;
    }
  }

  function translateElementAttrs(el) {
    if (!el || el.nodeType !== 1) return;
    if (SKIP_TAGS[el.tagName]) return;

    for (var i = 0; i < TRANSLATABLE_ATTRS.length; i++) {
      var attr = TRANSLATABLE_ATTRS[i];
      if (!el.hasAttribute(attr)) continue;
      var val = el.getAttribute(attr);
      if (!val) continue;

      if (!enabled) {
        var map = origAttrMap.get(el);
        if (map && map[attr] && val === map[attr].zh) {
          el.setAttribute(attr, map[attr].en);
          delete map[attr];
        }
        continue;
      }

      var zh = translator.translateString(val);
      if (zh && zh !== val) {
        var store = origAttrMap.get(el);
        if (!store) {
          store = {};
          origAttrMap.set(el, store);
        }
        store[attr] = { en: val, zh: zh };
        el.setAttribute(attr, zh);
      }
    }
  }

  function walkSubtree(root) {
    if (!root) return;
    if (root.nodeType === 3) {
      translateTextNode(root);
      return;
    }
    if (root.nodeType !== 1 && root.nodeType !== 9) return;

    var startEl = root.nodeType === 9 ? root.body : root;
    if (!startEl) return;

    if (startEl.nodeType === 1) {
      translateElementAttrs(startEl);
    }

    var walker = document.createTreeWalker(
      startEl,
      NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT,
      {
        acceptNode: function (node) {
          if (node.nodeType === 1) {
            if (SKIP_TAGS[node.tagName]) return NodeFilter.FILTER_REJECT;
            return NodeFilter.FILTER_ACCEPT;
          }
          return NodeFilter.FILTER_ACCEPT;
        },
      }
    );

    var cur;
    while ((cur = walker.nextNode())) {
      if (cur.nodeType === 1) {
        translateElementAttrs(cur);
      } else if (cur.nodeType === 3) {
        translateTextNode(cur);
      }
    }
  }

  var pendingNodes = new Set();
  var scheduled = false;

  function flushPending() {
    scheduled = false;
    var batch = Array.from(pendingNodes);
    pendingNodes.clear();
    for (var i = 0; i < batch.length; i++) {
      var node = batch[i];
      if (!node || !node.isConnected) continue;
      if (node.nodeType === 3) {
        translateTextNode(node);
      } else if (node.nodeType === 1) {
        walkSubtree(node);
      }
    }
  }

  function scheduleNode(node) {
    if (!node) return;
    pendingNodes.add(node);
    if (!scheduled) {
      scheduled = true;
      if (typeof window.requestAnimationFrame === 'function') {
        window.requestAnimationFrame(flushPending);
      } else {
        setTimeout(flushPending, 16);
      }
    }
  }

  function showToast(msg) {
    try {
      var id = '__agy_zh_toast__';
      var existing = document.getElementById(id);
      if (existing) existing.remove();
      var div = document.createElement('div');
      div.id = id;
      div.setAttribute('data-agy-no-translate', '1');
      div.textContent = msg;
      div.style.cssText =
        'position:fixed;bottom:20px;right:20px;z-index:2147483647;' +
        'padding:8px 14px;border-radius:8px;font-size:13px;font-family:system-ui,sans-serif;' +
        'background:rgba(24,24,27,0.92);color:#fff;box-shadow:0 4px 16px rgba(0,0,0,0.3);' +
        'pointer-events:none;transition:opacity 0.25s ease;opacity:1;';
      document.body.appendChild(div);
      setTimeout(function () {
        div.style.opacity = '0';
        setTimeout(function () {
          if (div.parentNode) div.parentNode.removeChild(div);
        }, 300);
      }, 1800);
    } catch (_e) {}
  }

  var started = false;

  function isAllowedOrigin() {
    try {
      var host = window.location && window.location.hostname;
      var proto = window.location && window.location.protocol;
      if (!host && proto === 'about:') return true;
      return host === '127.0.0.1' || host === 'localhost' || host === '[::1]' || proto === 'file:';
    } catch (_e) {
      return true;
    }
  }

  function start() {
    if (started || !document.body) return;
    if (!isAllowedOrigin()) return;
    started = true;

    if (enabled) {
      walkSubtree(document.body);
      // Re-scan shortly after React initial hydration settles
      setTimeout(function () {
        if (enabled && document.body) walkSubtree(document.body);
      }, 400);
      setTimeout(function () {
        if (enabled && document.body) walkSubtree(document.body);
      }, 1500);
    }

    var observer = new MutationObserver(function (mutations) {
      if (!enabled) return;
      for (var i = 0; i < mutations.length; i++) {
        var m = mutations[i];
        if (m.type === 'characterData') {
          scheduleNode(m.target);
        } else if (m.type === 'attributes') {
          translateElementAttrs(m.target);
        } else if (m.type === 'childList') {
          for (var j = 0; j < m.addedNodes.length; j++) {
            scheduleNode(m.addedNodes[j]);
          }
        }
      }
    });

    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: TRANSLATABLE_ATTRS,
    });

    // Hotkey: Ctrl+Alt+L or Alt+Shift+L to toggle Simplified Chinese / Original English UI
    window.addEventListener('keydown', function (e) {
      var isL = (e.code === 'KeyL' || e.key === 'l' || e.key === 'L');
      var isCtrlAltL = e.ctrlKey && e.altKey && !e.shiftKey && !e.metaKey && isL;
      var isAltShiftL = !e.ctrlKey && e.altKey && e.shiftKey && !e.metaKey && isL;
      if (isCtrlAltL || isAltShiftL) {
        e.preventDefault();
        e.stopPropagation();
        enabled = !enabled;
        try {
          window.localStorage.setItem(STORAGE_KEY, enabled ? '1' : '0');
        } catch (_err) {}
        walkSubtree(document.body);
        showToast(
          enabled
            ? '已切换为简体中文界面（Ctrl+Alt+L / Alt+Shift+L 切回英文）'
            : 'Switched to English UI (Ctrl+Alt+L / Alt+Shift+L for 中文)'
        );
      }
    }, true);

    try {
      console.info('[Antigravity-ZH] Runtime i18n active (enabled=' + enabled + ')');
    } catch (_e) {}
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start, { once: true });
    window.addEventListener('load', start, { once: true });
  } else {
    start();
  }
})(typeof window !== 'undefined' ? window : globalThis);
