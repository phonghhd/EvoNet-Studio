import { render } from "preact";
import "./styles/studio-v3.css";
import { ErrorBoundary } from "./components/ErrorBoundary";
import type { PromptTemplate, StudioBridge } from "./types";
import { RagStudioView } from "./views/RagStudioView";
import { UnifiedWorkspaceView } from "./views/UnifiedWorkspaceView";

let activeMountEl: HTMLElement | null = null;
let pendingIntent: { enableRag?: boolean; prompt?: PromptTemplate | null } = {};

export function unmountActiveView(): void {
  if (activeMountEl) {
    try {
      render(null, activeMountEl);
    } catch {
      // ignore cleanup failures
    }
    activeMountEl = null;
  }
}

export function setPendingWorkspaceIntent(intent: { enableRag?: boolean; prompt?: PromptTemplate | null }): void {
  pendingIntent = { ...pendingIntent, ...intent };
}

export function mountUnifiedWorkspace(container: HTMLElement, bridge: StudioBridge = {}): void {
  unmountActiveView();
  const mergedBridge: StudioBridge = {
    ...bridge,
    initialEnableRag: bridge.initialEnableRag ?? pendingIntent.enableRag ?? false,
    initialPrompt: bridge.initialPrompt ?? pendingIntent.prompt ?? null,
  };
  pendingIntent = {};
  container.innerHTML = "";
  render(
    <ErrorBoundary name="Unified Workspace">
      <UnifiedWorkspaceView bridge={mergedBridge} />
    </ErrorBoundary>,
    container
  );
  activeMountEl = container;
}

export function mountRagStudio(container: HTMLElement, bridge: StudioBridge = {}): void {
  unmountActiveView();
  container.innerHTML = "";
  render(
    <ErrorBoundary name="RAG Studio">
      <RagStudioView bridge={bridge} />
    </ErrorBoundary>,
    container
  );
  activeMountEl = container;
}

const api = {
  mountUnifiedWorkspace,
  mountRagStudio,
  unmountActiveView,
  setPendingWorkspaceIntent,
  version: "3.0.0",
};

if (typeof window !== "undefined") {
  window.evoUI = api;
}

export default api;
