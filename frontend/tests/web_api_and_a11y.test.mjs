import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { describe, it } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = process.env.EVONET_REPO_ROOT || path.resolve(__dirname, "../..");
const apiJsPath = path.join(repoRoot, "evonet_studio", "web", "js", "api.js");
const dialogsJsPath = path.join(repoRoot, "evonet_studio", "web", "js", "ui_dialogs.js");

const apiMod = await import(pathToFileURL(apiJsPath).href);
const dialogsMod = await import(pathToFileURL(dialogsJsPath).href);

describe("evonet_studio/web/js/api.js UTF-8 Base64 & Markdown XSS safety", () => {
  it("contains zero deprecated escape() / unescape() calls", () => {
    const src = fs.readFileSync(apiJsPath, "utf-8");
    assert.equal(/\b(?:un)?escape\s*\(/.test(src), false, "Deprecated escape()/unescape() found in api.js");
  });

  it("round-trips Vietnamese Unicode, emoji, CJK, Cyrillic, and large payloads via utf8ToBase64 / base64ToUtf8", () => {
    const samples = [
      "Xin chào EvoNet-Studio! Nghị định 13/2023/NĐ-CP 🛡️✨",
      "日本語 • 中文 • 한국어 • Русский — 'quotes' & <tags>",
      "const msg = `Tiếng Việt: Ă Â Đ Ê Ô Ơ Ư — 100% chuẩn UTF-8 🚀`;\nconsole.log(msg);",
      "Tiếng Việt lặp lại ".repeat(5000), // >90KB payload verifies chunked encoding without stack overflow
    ];
    for (const text of samples) {
      const b64 = apiMod.utf8ToBase64(text);
      assert.equal(typeof b64, "string");
      assert.ok(b64.length > 0);
      assert.equal(apiMod.base64ToUtf8(b64), text);
    }
  });

  it("renderMarkdown escapes XSS vectors and encodes Vietnamese fenced code blocks losslessly", () => {
    const xssMd = [
      "<script>alert(1)</script>",
      '<img src=x onerror="alert(2)">',
      "javascript:alert(3)",
      "data:text/html,<script>alert(4)</script>",
      "",
      "```python",
      'def chao(): return "Xin chào Việt Nam 🇻🇳 <script>"',
      "```",
    ].join("\n");

    const html = apiMod.renderMarkdown(xssMd);
    assert.equal(html.includes("<script"), false, "Raw <script> tag must never appear in renderMarkdown output");
    assert.equal(html.includes("<img"), false, "Raw <img> tag must never appear in renderMarkdown output");
    assert.equal(html.includes("<a "), false, "Executable <a> link must not be produced from untrusted URI text");
    assert.equal(
      /<[^>]*\bon[a-z]+\s*=/i.test(html),
      false,
      "Inline HTML event handler attribute must never appear on any tag in renderMarkdown output"
    );
    assert.ok(html.includes("&lt;script&gt;alert(1)&lt;/script&gt;"));
    assert.ok(html.includes("&lt;img src=x onerror=&quot;alert(2)&quot;&gt;"));

    const m = html.match(/data-copy-b64="([^"]+)"/);
    assert.ok(m, "Expected data-copy-b64 attribute on fenced code block");
    const decoded = apiMod.base64ToUtf8(m[1]);
    assert.equal(decoded, 'def chao(): return "Xin chào Việt Nam 🇻🇳 <script>"');
  });
});

describe("evonet_studio/web/js/ui_dialogs.js createFocusTrap A11y behavior", () => {
  it("traps Tab/Shift+Tab cycling, invokes onEscape, and restores focus on deactivate", () => {
    const listeners = new Map();
    let activeEl = null;

    const makeBtn = (id) => ({
      id,
      hidden: false,
      isConnected: true,
      style: {},
      classList: { contains: () => false },
      parentElement: null,
      getAttribute: () => null,
      focus() {
        activeEl = this;
      },
    });

    const triggerBtn = makeBtn("trigger-btn");
    const firstBtn = makeBtn("modal-first");
    const lastBtn = makeBtn("modal-last");
    const modal = {
      attrs: new Map(),
      focus() {
        activeEl = this;
      },
      hasAttribute(k) {
        return this.attrs.has(k);
      },
      setAttribute(k, v) {
        this.attrs.set(k, v);
      },
      contains(el) {
        return el === firstBtn || el === lastBtn || el === modal;
      },
      querySelectorAll() {
        return [firstBtn, lastBtn];
      },
    };
    firstBtn.parentElement = modal;
    lastBtn.parentElement = modal;

    const prevDoc = globalThis.document;
    globalThis.document = {
      get activeElement() {
        return activeEl;
      },
      addEventListener(type, fn) {
        listeners.set(type, fn);
      },
      removeEventListener(type, fn) {
        if (listeners.get(type) === fn) listeners.delete(type);
      },
    };

    try {
      triggerBtn.focus();
      assert.equal(activeEl, triggerBtn);

      let escaped = false;
      const trap = dialogsMod.createFocusTrap(modal, {
        initialFocus: firstBtn,
        onEscape: () => {
          escaped = true;
        },
      });

      trap.activate();
      assert.equal(trap.isActive(), true);
      assert.equal(activeEl, firstBtn);
      assert.equal(modal.attrs.get("tabindex"), "-1");

      const handler = listeners.get("keydown");
      assert.equal(typeof handler, "function");

      // Shift+Tab on first element wraps around to last element
      let prevented = false;
      handler({ key: "Tab", shiftKey: true, preventDefault: () => { prevented = true; } });
      assert.equal(prevented, true);
      assert.equal(activeEl, lastBtn);

      // Tab on last element wraps around to first element
      prevented = false;
      handler({ key: "Tab", shiftKey: false, preventDefault: () => { prevented = true; } });
      assert.equal(prevented, true);
      assert.equal(activeEl, firstBtn);

      // Escape triggers onEscape callback
      prevented = false;
      handler({ key: "Escape", preventDefault: () => { prevented = true; } });
      assert.equal(prevented, true);
      assert.equal(escaped, true);

      // Deactivate removes listener and restores focus to trigger button
      trap.deactivate({ restoreFocus: true });
      assert.equal(trap.isActive(), false);
      assert.equal(listeners.has("keydown"), false);
      assert.equal(activeEl, triggerBtn);
    } finally {
      if (prevDoc === undefined) delete globalThis.document;
      else globalThis.document = prevDoc;
    }
  });
});
