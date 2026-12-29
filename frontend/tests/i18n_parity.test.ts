import assert from "node:assert/strict";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { afterEach, describe, it } from "node:test";
import { DICT, SUPPORTED_LANGS, translateKey } from "../src/i18n";

const EXPECTED_LANGS = ["vi", "en", "fr", "de", "ru", "zh", "ja", "ko"] as const;
const originalWindow = (globalThis as Record<string, unknown>).window;

afterEach(() => {
  if (originalWindow === undefined) {
    delete (globalThis as Record<string, unknown>).window;
  } else {
    (globalThis as Record<string, unknown>).window = originalWindow;
  }
});

describe("8-language i18n parity (translations.ts & evonet_studio/web/js/i18n.js)", () => {
  it("frontend/src/i18n/translations.ts defines all 8 languages with zero empty keys", () => {
    assert.deepEqual([...SUPPORTED_LANGS], [...EXPECTED_LANGS]);
    const keys = Object.keys(DICT);
    assert.ok(keys.length >= 40, `Expected >=40 translation keys, got ${keys.length}`);

    for (const key of keys) {
      const entry = DICT[key];
      for (const lang of EXPECTED_LANGS) {
        assert.equal(typeof entry[lang], "string", `Missing lang '${lang}' for key '${key}' in translations.ts`);
        assert.ok(entry[lang].trim().length > 0, `Empty translation for '${key}.${lang}' in translations.ts`);
      }
    }
  });

  it("evonet_studio/web/js/i18n.js defines all 8 languages with zero empty DICT keys and shares ErrorBoundary keys", async () => {
    const repoRoot = process.env.EVONET_REPO_ROOT || path.resolve(process.cwd(), "..");
    const i18nJsPath = path.join(repoRoot, "evonet_studio", "web", "js", "i18n.js");
    const webI18n = (await import(pathToFileURL(i18nJsPath).href)) as {
      LANGUAGES: Array<{ code: string; short: string; flag: string; name: string }>;
      DICT: Record<string, Record<string, string>>;
      setLang: (code: string) => string;
      getLang: () => string;
      t: (key: string, fallback?: string) => string;
    };

    assert.deepEqual(
      webI18n.LANGUAGES.map((l) => l.code),
      [...EXPECTED_LANGS]
    );

    const webKeys = Object.keys(webI18n.DICT);
    assert.ok(webKeys.length >= 30, `Expected >=30 keys in web i18n.js, got ${webKeys.length}`);
    for (const key of webKeys) {
      const entry = webI18n.DICT[key];
      for (const lang of EXPECTED_LANGS) {
        assert.equal(typeof entry[lang], "string", `Missing lang '${lang}' for key '${key}' in i18n.js`);
        assert.ok(entry[lang].trim().length > 0, `Empty translation for '${key}.${lang}' in i18n.js`);
      }
    }

    // Shared ErrorBoundary keys stay in sync across web i18n.js and Preact translations.ts
    for (const sharedKey of [
      "err.boundary.title_prefix",
      "err.boundary.default_name",
      "err.boundary.subtitle",
      "err.boundary.unknown",
      "err.boundary.retry",
    ]) {
      assert.ok(sharedKey in webI18n.DICT, `Missing shared key ${sharedKey} in i18n.js`);
      assert.ok(sharedKey in DICT, `Missing shared key ${sharedKey} in translations.ts`);
      for (const lang of EXPECTED_LANGS) {
        assert.equal(webI18n.DICT[sharedKey][lang], DICT[sharedKey][lang]);
      }
    }

    // Verify frontend translateKey bridges to window.evoI18n.t when available
    webI18n.setLang("ja");
    (globalThis as Record<string, unknown>).window = { evoI18n: webI18n };
    assert.equal(translateKey("nav.overview", "ja"), webI18n.DICT["nav.overview"].ja);
    assert.equal(translateKey("err.boundary.retry", "ja"), webI18n.DICT["err.boundary.retry"].ja);
    // Preact-only key falls back cleanly to translations.ts DICT
    assert.equal(translateKey("ws.send", "ja"), DICT["ws.send"].ja);
    webI18n.setLang("vi");
  });
});
