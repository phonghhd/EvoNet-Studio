import assert from "node:assert/strict";
import { afterEach, describe, it } from "node:test";
import type { ComponentChildren, VNode } from "preact";
import { ErrorBoundary } from "../src/components/ErrorBoundary";

const originalWindow = (globalThis as Record<string, unknown>).window;
const originalDocument = (globalThis as Record<string, unknown>).document;

afterEach(() => {
  if (originalWindow === undefined) {
    delete (globalThis as Record<string, unknown>).window;
  } else {
    (globalThis as Record<string, unknown>).window = originalWindow;
  }
  if (originalDocument === undefined) {
    delete (globalThis as Record<string, unknown>).document;
  } else {
    (globalThis as Record<string, unknown>).document = originalDocument;
  }
});

function collectText(node: ComponentChildren, out: string[] = []): string[] {
  if (node == null || typeof node === "boolean") return out;
  if (typeof node === "string" || typeof node === "number") {
    out.push(String(node));
    return out;
  }
  if (Array.isArray(node)) {
    for (const item of node) collectText(item, out);
    return out;
  }
  const vn = node as VNode<Record<string, unknown>>;
  if (vn.props && "children" in vn.props) {
    collectText(vn.props.children as ComponentChildren, out);
  }
  return out;
}

function findButton(node: ComponentChildren): VNode<Record<string, unknown>> | null {
  if (node == null || typeof node !== "object") return null;
  if (Array.isArray(node)) {
    for (const item of node) {
      const found = findButton(item);
      if (found) return found;
    }
    return null;
  }
  const vn = node as VNode<Record<string, unknown>>;
  if (vn.type === "button") return vn;
  if (vn.props && "children" in vn.props) {
    return findButton(vn.props.children as ComponentChildren);
  }
  return null;
}

describe("ErrorBoundary state transitions & i18n fallback", () => {
  it("captures Error instances and non-Error throwables cleanly via getDerivedStateFromError", () => {
    assert.deepEqual(ErrorBoundary.getDerivedStateFromError(new Error("Render boom")), {
      hasError: true,
      errorMessage: "Render boom",
    });
    assert.deepEqual(ErrorBoundary.getDerivedStateFromError("string failure"), {
      hasError: true,
      errorMessage: "string failure",
    });
    assert.deepEqual(ErrorBoundary.getDerivedStateFromError(""), {
      hasError: true,
      errorMessage: "Unknown UI error",
    });
  });

  it("renders children when healthy, renders localized alert card on error, and resets cleanly", () => {
    (globalThis as Record<string, unknown>).document = { documentElement: { lang: "en" } };

    const boundary = new ErrorBoundary({ name: "Unified Workspace", children: "Healthy Child" });
    assert.equal(boundary.render(), "Healthy Child");

    // Simulate React/Preact error transition
    boundary.state = ErrorBoundary.getDerivedStateFromError(new Error("Simulated crash"));
    const fallback = boundary.render() as VNode<Record<string, unknown>>;
    assert.equal(fallback.type, "div");
    assert.equal(fallback.props.role, "alert");

    const text = collectText(fallback).join(" ");
    assert.match(text, /Unable to render/);
    assert.match(text, /Unified Workspace/);
    assert.match(text, /Simulated crash/);
    assert.match(text, /Reload component/);

    // Clicking the retry button triggers setState({ hasError: false, errorMessage: "" })
    let nextState: unknown = null;
    boundary.setState = ((partial: unknown) => {
      nextState = partial;
    }) as typeof boundary.setState;

    const retryBtn = findButton(fallback);
    assert.ok(retryBtn, "Expected retry button in ErrorBoundary fallback");
    assert.equal(typeof retryBtn.props.onClick, "function");
    (retryBtn.props.onClick as () => void)();
    assert.deepEqual(nextState, { hasError: false, errorMessage: "" });
  });
});
