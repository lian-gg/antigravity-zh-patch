'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');
const { createTranslator } = require('../i18n_runtime.js');

const dict = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'dict_zh.json'), 'utf8'));
const tr = createTranslator(dict);

// 1. Exact matches
assert.strictEqual(tr.translateString('New Conversation'), '新建对话');
assert.strictEqual(tr.translateString('Tool Execution Policy'), '工具执行策略');
assert.strictEqual(tr.translateString('Proceed in Sandbox'), '在沙箱中自动执行');
assert.strictEqual(tr.translateString('MCP Servers'), 'MCP 服务器');
assert.strictEqual(tr.translateString('Background Tasks'), '后台任务');

// 2. Preserves leading & trailing whitespace
assert.strictEqual(tr.translateString('  Copy  '), '  复制  ');
assert.strictEqual(tr.translateString('\nSettings '), '\n设置 ');

// 3. Dynamic regex patterns
assert.strictEqual(tr.translateString('3 files changed'), '已修改 3 个文件');
assert.strictEqual(tr.translateString('1 file changed'), '已修改 1 个文件');
assert.strictEqual(tr.translateString('2 agents running'), '2 个智能体运行中');
assert.strictEqual(tr.translateString('Thought for 4.5s'), '思考耗时 4.5 秒');
assert.strictEqual(tr.translateString('Thought for 1m 20s'), '思考耗时 1 分 20 秒');
assert.strictEqual(tr.translateString('Page 2 of 10'), '第 2 / 10 页');
assert.strictEqual(tr.translateString('5 minutes ago'), '5 分钟前');
assert.strictEqual(tr.translateString('Open Subagent: Codebase Researcher'), '打开子智能体：Codebase Researcher');

// 4. Safe skips (already CJK, too short, too long, code/filenames)
assert.strictEqual(tr.translateString('已经是中文'), null);
assert.strictEqual(tr.translateString('a'), null);
assert.strictEqual(tr.translateString(''), null);
assert.strictEqual(tr.translateString('main.js'), null);
assert.strictEqual(tr.translateString('useState'), null);
assert.strictEqual(tr.translateString('A'.repeat(300)), null);

// 5. Simulate Electron CommonJS preload environment (both `module.exports` AND `window` exist!)
const vm = require('vm');
const runtimeSrc = fs.readFileSync(path.join(__dirname, '..', 'i18n_runtime.js'), 'utf8');
let observed = false;
let keydownHandler = null;
const storage = {};
const fakeTextNode = {
  nodeType: 3,
  nodeValue: 'New Conversation',
  parentElement: {
    nodeType: 1,
    tagName: 'SPAN',
    closest: () => null,
    hasAttribute: () => false,
  },
};
let walkerIdx = 0;
const fakeWindow = {
  location: { hostname: '127.0.0.1', protocol: 'https:' },
  localStorage: {
    getItem: (k) => (k in storage ? storage[k] : null),
    setItem: (k, v) => { storage[k] = String(v); },
  },
  addEventListener: (ev, fn) => {
    if (ev === 'keydown') keydownHandler = fn;
  },
  requestAnimationFrame: (fn) => fn(),
};
const fakeDocument = {
  readyState: 'complete',
  body: {
    nodeType: 1,
    tagName: 'BODY',
    hasAttribute: () => false,
    appendChild: () => {},
  },
  getElementById: () => null,
  createElement: () => ({ setAttribute: () => {}, style: {}, parentNode: null }),
  createTreeWalker: () => {
    walkerIdx = 0;
    return {
      nextNode: () => (walkerIdx++ === 0 ? fakeTextNode : null),
    };
  },
  addEventListener: () => {},
};
const sandbox = {
  __AGY_ZH_DICT__: dict,
  module: { exports: {} },
  exports: {},
  window: fakeWindow,
  document: fakeDocument,
  NodeFilter: { SHOW_ELEMENT: 1, SHOW_TEXT: 4, FILTER_ACCEPT: 1, FILTER_REJECT: 2 },
  MutationObserver: function () {
    this.observe = () => { observed = true; };
  },
  setTimeout: () => {},
  console: { info: () => {}, error: () => {} },
};
vm.runInNewContext(runtimeSrc, sandbox);
assert.strictEqual(fakeWindow.__AGY_ZH_INITIALIZED__, true, 'Must initialize even when module.exports exists');
assert.strictEqual(observed, true, 'MutationObserver must be attached');
assert.strictEqual(typeof keydownHandler, 'function', 'Keydown handler must be registered');
assert.strictEqual(fakeTextNode.nodeValue, '新建对话', 'Initial DOM text must be translated');

// Toggle to English via Ctrl+Alt+L
keydownHandler({ ctrlKey: true, altKey: true, shiftKey: false, metaKey: false, code: 'KeyL', key: 'l', preventDefault: () => {}, stopPropagation: () => {} });
assert.strictEqual(fakeTextNode.nodeValue, 'New Conversation', 'Ctrl+Alt+L must restore English');

// Toggle back to Chinese via Alt+Shift+L
keydownHandler({ ctrlKey: false, altKey: true, shiftKey: true, metaKey: false, code: 'KeyL', key: 'L', preventDefault: () => {}, stopPropagation: () => {} });
assert.strictEqual(fakeTextNode.nodeValue, '新建对话', 'Alt+Shift+L must switch back to Chinese');

console.log('ALL I18N RUNTIME & ELECTRON PRELOAD SIMULATION TESTS PASSED (' + Object.keys(dict.exact).length + ' exact + ' + dict.patterns.length + ' patterns)');
