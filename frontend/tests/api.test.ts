import assert from "node:assert/strict";
import { afterEach, describe, it } from "node:test";
import { apiGet, apiPost, humanizeError, mergeHeaders } from "../src/lib/api";

const originalWindow = (globalThis as Record<string, unknown>).window;
const originalFetch = globalThis.fetch;

afterEach(() => {
  if (originalWindow === undefined) {
    delete (globalThis as Record<string, unknown>).window;
  } else {
    (globalThis as Record<string, unknown>).window = originalWindow;
  }
  globalThis.fetch = originalFetch;
});

function setMockWindow(mockWin: Record<string, unknown>): void {
  (globalThis as Record<string, unknown>).window = mockWin;
}

describe("frontend/src/lib/api.ts auth parity & error humanization", () => {
  it("injects Authorization: Bearer when window.evoApp.getEntToken() returns a token", () => {
    setMockWindow({
      evoApp: { getEntToken: () => "tok-enterprise-abc123" },
    });

    const hdrs = mergeHeaders({ "Content-Type": "application/json" });
    assert.equal(hdrs["X-Requested-With"], "XMLHttpRequest");
    assert.equal(hdrs["Content-Type"], "application/json");
    assert.equal(hdrs.Authorization, "Bearer tok-enterprise-abc123");
  });

  it("does NOT overwrite explicit Authorization or X-API-Key headers (case-insensitive)", () => {
    setMockWindow({
      evoApp: { getEntToken: () => "tok-should-not-overwrite" },
    });

    const withAuth = mergeHeaders({ authorization: "Bearer custom-explicit-token" });
    assert.equal(withAuth.authorization, "Bearer custom-explicit-token");
    assert.equal(withAuth.Authorization, undefined);

    const withApiKey = mergeHeaders({ "X-API-Key": "evonet_sk_live_999" });
    assert.equal(withApiKey["X-API-Key"], "evonet_sk_live_999");
    assert.equal(withApiKey.Authorization, undefined);

    const withLowerApiKey = mergeHeaders({ "x-api-key": "evonet_sk_live_888" });
    assert.equal(withLowerApiKey.Authorization, undefined);
  });

  it("omits Authorization header when token is empty or whitespace", () => {
    setMockWindow({
      evoApp: { getEntToken: () => "   " },
    });
    const hdrs = mergeHeaders();
    assert.equal(hdrs["X-Requested-With"], "XMLHttpRequest");
    assert.equal(hdrs.Authorization, undefined);
  });

  it("sends Bearer header through apiGet/apiPost and triggers requireLogin on 401 in Enterprise mode", async () => {
    let loginPrompted = 0;
    const seenRequests: Array<{ url: string; headers: Record<string, string>; method?: string }> = [];

    setMockWindow({
      evoEdition: "Enterprise",
      evoApp: {
        getEntToken: () => "ent-jwt-xyz",
        requireLogin: () => {
          loginPrompted += 1;
        },
      },
    });

    globalThis.fetch = (async (input: string | URL | Request, init?: RequestInit) => {
      const url = String(input);
      seenRequests.push({
        url,
        headers: (init?.headers || {}) as Record<string, string>,
        method: init?.method,
      });
      if (url.includes("/unauth")) {
        return new Response(JSON.stringify({ detail: "Enterprise SSO bearer token required" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ ok: true, count: 42 }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const ok = await apiGet<{ ok: boolean; count: number }>("/api/rag/stats");
    assert.deepEqual(ok, { ok: true, count: 42 });
    assert.equal(seenRequests[0].headers.Authorization, "Bearer ent-jwt-xyz");
    assert.equal(seenRequests[0].headers["X-Requested-With"], "XMLHttpRequest");

    await assert.rejects(
      () => apiPost("/api/unauth", { hello: "world" }),
      (err: unknown) => {
        assert.ok(err instanceof Error);
        assert.match(err.message, /Enterprise SSO/i);
        return true;
      }
    );
    assert.equal(loginPrompted, 1);
  });

  it("humanizes known backend RBAC, license, and HTTP status errors cleanly", () => {
    assert.match(humanizeError("Admin role required", 403), /Quản trị viên \(Admin\)/);
    assert.match(humanizeError("User is read-only and cannot invoke POST", 403), /Viewer/);
    assert.match(humanizeError("Enterprise SSO bearer token required", 401), /Enterprise SSO/);
    assert.match(humanizeError("License user limit reached (10/10)", 403), /giới hạn tài khoản/);
    assert.match(humanizeError("License tenant limit reached (3/3)", 403), /giới hạn Tenant/);
    assert.match(humanizeError("", 401), /HTTP 401/);
    assert.match(humanizeError("", 403), /HTTP 403/);
    assert.match(humanizeError("", 429), /HTTP 429/);
    assert.match(humanizeError("", 503), /HTTP 503/);
  });
});
