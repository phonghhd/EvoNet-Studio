import { apiPost, streamPostSSE } from "../../lib/api";
import type { ChatMessage, CitationItem, VisionImageAttachment } from "../../types";
import {
  applyMcpSseEvent,
  buildChatStreamPayload,
  buildMcpStreamPayload,
  estimateSpeedLabel,
  type McpLiveAccumulator,
  type ModelSettingsForm,
} from "./WorkspaceHelpers";

export async function runMcpToolStream(args: {
  text: string;
  tenantId: string;
  images: VisionImageAttachment[];
  activeSchema: Record<string, unknown> | null;
  schemaName: string;
  signal: AbortSignal;
  onUpdateMessages: (updater: (prev: ChatMessage[]) => ChatMessage[]) => void;
  notify: (msg: string, kind?: "info" | "ok" | "warn" | "error") => void;
}): Promise<void> {
  const acc: McpLiveAccumulator = { tools: [], answer: "", pending: [], structValid: null, schemaErrors: [] };
  args.onUpdateMessages((prev) => [
    ...prev,
    { role: "user", content: args.text, images: args.images.length ? args.images : undefined },
    { role: "assistant", content: "🔧 Đang khởi chạy vòng lặp Native ReAct MCP..." },
  ]);

  try {
    await streamPostSSE(
      "/api/enterprise/agents/tool-chat/stream",
      buildMcpStreamPayload({
        message: args.text,
        tenantId: args.tenantId,
        images: args.images,
        responseSchema: args.activeSchema,
        responseSchemaName: args.schemaName,
      }),
      (ev, d) => {
        const updated = applyMcpSseEvent(acc, ev, d);
        args.onUpdateMessages((prev) => [...prev.slice(0, -1), updated]);
      },
      args.signal
    );
  } catch (err) {
    if (!(err instanceof Error && err.name === "AbortError")) {
      const emsg = err instanceof Error ? err.message : String(err);
      args.onUpdateMessages((prev) => [...prev.slice(0, -1), { role: "assistant", content: `❌ ${emsg}` }]);
      args.notify(emsg, "error");
    }
  }
}

export async function runPrimaryChatStream(args: {
  text: string;
  history: ChatMessage[];
  chatId: string;
  tenantId: string;
  enableMemgpt: boolean;
  enableRag: boolean;
  form: ModelSettingsForm;
  loadedModelName?: string;
  images: VisionImageAttachment[];
  activeSchema: Record<string, unknown> | null;
  schemaName: string;
  signal: AbortSignal;
  onEnsureChatId: (cid: string) => void;
  onUpdateMessages: (updater: (prev: ChatMessage[]) => ChatMessage[]) => void;
  onAfterDone: () => Promise<void>;
  notify: (msg: string, kind?: "info" | "ok" | "warn" | "error") => void;
}): Promise<void> {
  let cid = args.chatId;
  if (!cid) {
    try {
      const created = await apiPost<{ session?: { chat_id?: string } }>("/api/chat/sessions", {
        title: args.text.slice(0, 42),
        system_prompt: args.form.systemPrompt.trim(),
        tenant_id: args.tenantId,
      });
      cid = created.session?.chat_id || "";
      args.onEnsureChatId(cid);
    } catch {
      // continue stateless if session creation fails
    }
  }

  args.onUpdateMessages((prev) => [
    ...prev,
    { role: "user", content: args.text, images: args.images.length ? args.images : undefined },
    { role: "assistant", content: "" },
  ]);

  const t0 = performance.now();
  let finalAnswer = "";
  let citations: CitationItem[] = [];
  let traceId = "";
  let dlpAction = "";
  let structuredValid: boolean | null = null;
  let schemaErrors: string[] = [];
  let streamErr: Error | null = null;

  try {
    await streamPostSSE(
      "/api/chat/stream",
      buildChatStreamPayload({
        message: args.text,
        history: args.history,
        chatId: cid,
        tenantId: args.tenantId,
        enableMemgpt: args.enableMemgpt,
        enableRag: args.enableRag,
        form: args.form,
        images: args.images,
        responseSchema: args.activeSchema,
        responseSchemaName: args.schemaName,
      }),
      (ev, d) => {
        if (ev === "token") {
          if (d.delta !== undefined) finalAnswer += String(d.delta);
          else if (d.text !== undefined) finalAnswer = String(d.text);
          args.onUpdateMessages((prev) =>
            prev.length ? [...prev.slice(0, -1), { ...prev[prev.length - 1], content: finalAnswer }] : prev
          );
        } else if (ev === "done") {
          if (d.text !== undefined) finalAnswer = String(d.text);
          if (Array.isArray(d.citations)) citations = d.citations as CitationItem[];
          if (typeof d.trace_id === "string") traceId = d.trace_id;
          if (typeof d.dlp_action === "string") dlpAction = d.dlp_action;
          if (typeof d.structured_valid === "boolean") structuredValid = d.structured_valid;
          if (Array.isArray(d.schema_errors)) schemaErrors = d.schema_errors.map(String);
        } else if (ev === "error") {
          streamErr = new Error(String(d.error || d.detail || "Lỗi suy luận SSE"));
        }
      },
      args.signal
    );

    if (streamErr) throw streamErr;

    args.onUpdateMessages((prev) =>
      prev.length
        ? [
            ...prev.slice(0, -1),
            {
              role: "assistant",
              content: finalAnswer || "(Trống)",
              citations,
              trace_id: traceId || undefined,
              dlp_action: dlpAction || undefined,
              speed_label: estimateSpeedLabel(finalAnswer, performance.now() - t0),
              model: args.loadedModelName,
              structured_valid: structuredValid,
              schema_errors: schemaErrors,
            },
          ]
        : prev
    );
    await args.onAfterDone();
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      args.onUpdateMessages((prev) => [
        ...prev.slice(0, -1),
        { role: "assistant", content: finalAnswer || "(Đã dừng bởi người dùng)", speed_label: "⏹ Đã dừng" },
      ]);
    } else {
      const emsg = err instanceof Error ? err.message : String(err);
      args.onUpdateMessages((prev) => [...prev.slice(0, -1), { role: "assistant", content: `❌ ${emsg}` }]);
      args.notify(emsg, "error");
    }
  }
}
