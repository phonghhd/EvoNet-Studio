import type { ChatMessage, VisionImageAttachment } from "../../types";

export interface JsonSchemaPreset {
  labelKey: string;
  name: string;
  schema: string;
}

export interface RolePreset {
  labelKey: string;
  prompt: string;
  enableRag?: boolean;
}

export interface StarterCardDef {
  id: string;
  titleKey: string;
  subKey: string;
  prompt?: string;
  enableRag?: boolean;
  openRunner?: boolean;
}

export interface ModelSettingsForm {
  backend: string;
  modelPath: string;
  baseUrl: string;
  apiKey: string;
  systemPrompt: string;
  temperature: string;
  topP: string;
  maxTokens: string;
  repPenalty: string;
}

export interface SchemaConfigState {
  enabled: boolean;
  name: string;
  text: string;
}

export const JSON_SCHEMA_PRESETS: Record<string, JsonSchemaPreset> = {
  summary: {
    labelKey: "ws.schema.summary",
    name: "document_summary",
    schema: JSON.stringify(
      {
        type: "object",
        required: ["title", "key_points", "action_items"],
        properties: {
          title: { type: "string" },
          key_points: { type: "array", items: { type: "string" } },
          action_items: { type: "array", items: { type: "string" } },
        },
        additionalProperties: false,
      },
      null,
      2
    ),
  },
  contract: {
    labelKey: "ws.schema.contract",
    name: "contract_extract",
    schema: JSON.stringify(
      {
        type: "object",
        required: ["parties", "effective_date", "risk_level", "risks"],
        properties: {
          parties: { type: "array", items: { type: "string" } },
          effective_date: { type: "string" },
          risk_level: { type: "string", enum: ["low", "medium", "high"] },
          risks: { type: "array", items: { type: "string" } },
        },
      },
      null,
      2
    ),
  },
  nd13: {
    labelKey: "ws.schema.nd13",
    name: "nd13_compliance",
    schema: JSON.stringify(
      {
        type: "object",
        required: ["compliant", "pii_detected", "recommendations"],
        properties: {
          compliant: { type: "boolean" },
          pii_detected: { type: "array", items: { type: "string" } },
          recommendations: { type: "array", items: { type: "string" } },
        },
      },
      null,
      2
    ),
  },
};

export const ROLE_PRESETS: Record<string, RolePreset> = {
  general: {
    labelKey: "ws.preset.general",
    prompt: "Bạn là trợ lý AI chuyên nghiệp, trả lời chính xác, rõ ràng và súc tích bằng Markdown.",
  },
  coder: {
    labelKey: "ws.preset.coder",
    prompt: "Bạn là kỹ sư phần mềm cao cấp. Viết mã sạch, an toàn, có chú thích ngắn gọn và giải thích giải pháp rõ ràng.",
  },
  reasoning: {
    labelKey: "ws.preset.reasoning",
    prompt: "Hãy suy luận từng bước thật chặt chẽ, kiểm chứng logic và trình bày kết luận rõ ràng.",
  },
  translate: {
    labelKey: "ws.preset.translate",
    prompt: "Bạn là biên dịch viên chuyên nghiệp. Dịch tự nhiên, chuẩn thuật ngữ chuyên ngành và giữ nguyên ngữ cảnh.",
  },
  summarize: {
    labelKey: "ws.preset.summarize",
    prompt: "Tóm tắt nội dung thành các gạch đầu dòng ngắn gọn, nổi bật các ý chính và con số quan trọng.",
  },
  rag: {
    labelKey: "ws.preset.rag",
    prompt: "Trả lời trung thực dựa trên tài liệu nội bộ RAG được cung cấp và nêu rõ nguồn trích dẫn [1], [2].",
    enableRag: true,
  },
};

export const WORKSPACE_STARTERS: readonly StarterCardDef[] = [
  {
    id: "rag",
    titleKey: "ws.starter.rag.title",
    subKey: "ws.starter.rag.sub",
    enableRag: true,
    prompt: "Tóm tắt những điểm quan trọng nhất trong kho tài liệu .vaidb hiện tại và kèm trích dẫn nguồn.",
  },
  {
    id: "ft",
    titleKey: "ws.starter.ft.title",
    subKey: "ws.starter.ft.sub",
    prompt: "So sánh ưu nhược điểm giữa QLoRA, DoRA và Full Fine-Tuning cho mô hình tiếng Việt 7B.",
  },
  {
    id: "nd13",
    titleKey: "ws.starter.nd13.title",
    subKey: "ws.starter.nd13.sub",
    prompt: "Đề xuất checklist bảo vệ dữ liệu cá nhân theo Nghị định 13/2023/NĐ-CP khi triển khai AI nội bộ.",
  },
  {
    id: "models",
    titleKey: "ws.starter.models.title",
    subKey: "ws.starter.models.sub",
    openRunner: true,
  },
];

export function parseFiniteNum(raw: string, fallback: number): number {
  const s = String(raw ?? "").trim();
  if (!s) return fallback;
  const n = Number(s);
  return Number.isFinite(n) ? n : fallback;
}

export function parseJsonSchemaText(
  schemaText: string
): { ok: true; value: Record<string, unknown> } | { ok: false; error: string } {
  try {
    const parsed: unknown = JSON.parse(schemaText);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return { ok: true, value: parsed as Record<string, unknown> };
    }
    return { ok: false, error: "JSON Schema phải là một JSON object hợp lệ." };
  } catch (err) {
    return {
      ok: false,
      error: `JSON Schema lỗi cú pháp: ${err instanceof Error ? err.message : String(err)}`,
    };
  }
}

export function buildChatStreamPayload(args: {
  message: string;
  history: ChatMessage[];
  chatId?: string;
  tenantId?: string;
  enableMemgpt: boolean;
  enableRag: boolean;
  form: ModelSettingsForm;
  images: VisionImageAttachment[];
  responseSchema: Record<string, unknown> | null;
  responseSchemaName: string;
}): Record<string, unknown> {
  return {
    message: args.message,
    history: args.history.slice(-12).map((m) => ({ role: m.role, content: m.content })),
    chat_id: args.chatId || undefined,
    tenant_id: args.tenantId || undefined,
    enable_memgpt: args.enableMemgpt,
    enable_rag: args.enableRag,
    show_speed: !args.responseSchema,
    system_prompt: args.form.systemPrompt.trim(),
    temperature: parseFiniteNum(args.form.temperature, 0.7),
    top_p: parseFiniteNum(args.form.topP, 0.9),
    max_tokens: parseFiniteNum(args.form.maxTokens, 1024),
    repetition_penalty: parseFiniteNum(args.form.repPenalty, 1.1),
    images: args.images,
    response_schema: args.responseSchema,
    response_schema_name: args.responseSchemaName,
  };
}

export function buildMcpStreamPayload(args: {
  message: string;
  tenantId?: string;
  images: VisionImageAttachment[];
  responseSchema: Record<string, unknown> | null;
  responseSchemaName: string;
  maxSteps?: number;
}): Record<string, unknown> {
  return {
    message: args.message,
    tenant_id: args.tenantId || null,
    max_steps: args.maxSteps ?? 4,
    images: args.images,
    response_schema: args.responseSchema,
    response_schema_name: args.responseSchemaName,
  };
}

export function estimateSpeedLabel(answer: string, elapsedMs: number): string {
  const sec = Math.max(0.05, elapsedMs / 1000);
  const estTok = Math.max(1, Math.round(answer.split(/\s+/).filter(Boolean).length * 1.3));
  return `⚡ ${(estTok / sec).toFixed(1)} tok/s • ${sec.toFixed(1)}s`;
}

export async function readVisionImageFiles(
  files: FileList | File[],
  existingCount: number,
  notify: (msg: string, kind?: "info" | "ok" | "warn" | "error") => void
): Promise<VisionImageAttachment[]> {
  const arr = Array.from(files).filter((f) => f.type.startsWith("image/"));
  if (!arr.length) {
    notify("Vui lòng chọn tệp ảnh PNG, JPEG, WEBP hoặc GIF.", "warn");
    return [];
  }
  const remaining = Math.max(0, 4 - existingCount);
  if (remaining <= 0) {
    notify("Tối đa 4 ảnh Vision mỗi lượt gửi.", "warn");
    return [];
  }
  const nextImgs: VisionImageAttachment[] = [];
  for (const file of arr.slice(0, remaining)) {
    if (file.size > 8 * 1024 * 1024) {
      notify(`Ảnh '${file.name}' vượt quá 8 MB.`, "warn");
      continue;
    }
    const dataUrl = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ""));
      reader.onerror = () => reject(new Error("Không thể đọc tệp ảnh."));
      reader.readAsDataURL(file);
    });
    nextImgs.push({
      name: file.name,
      mime_type: file.type || "image/png",
      data_url: dataUrl,
      size_bytes: file.size,
    });
  }
  return nextImgs;
}

export interface McpLiveAccumulator {
  tools: NonNullable<ChatMessage["tool_calls"]>;
  answer: string;
  pending: string[];
  structValid: boolean | null;
  schemaErrors: string[];
}

export function applyMcpSseEvent(acc: McpLiveAccumulator, ev: string, d: Record<string, unknown>): ChatMessage {
  if (ev === "tool_call") {
    acc.tools.push({
      tool: String(d.name || "tool"),
      name: String(d.name || "tool"),
      arguments: (d.arguments as Record<string, unknown>) || {},
      status: "running",
    });
  } else if (ev === "tool_result") {
    const idx = acc.tools.findIndex((x) => x.name === String(d.name || "") && x.status === "running");
    const approvalId = typeof d.approval_id === "string" ? d.approval_id : undefined;
    if (idx >= 0) {
      acc.tools[idx] = { ...acc.tools[idx], status: String(d.status || "ok"), approval_id: approvalId };
    } else {
      acc.tools.push({ tool: String(d.name || "tool"), status: String(d.status || "ok"), approval_id: approvalId });
    }
  } else if (ev === "hitl_pending") {
    const aid = String(d.approval_id || "");
    if (aid && !acc.pending.includes(aid)) acc.pending.push(aid);
  } else if (ev === "token") {
    if (d.delta !== undefined) acc.answer += String(d.delta);
    else if (d.text !== undefined) acc.answer = String(d.text);
  } else if (ev === "done") {
    if (typeof d.answer === "string") acc.answer = d.answer;
    if (Array.isArray(d.pending_approvals)) acc.pending = d.pending_approvals.map(String);
    if (typeof d.structured_valid === "boolean") acc.structValid = d.structured_valid;
    if (Array.isArray(d.schema_errors)) acc.schemaErrors = d.schema_errors.map(String);
  } else if (ev === "error") {
    throw new Error(String(d.error || "MCP Stream Error"));
  }
  return {
    role: "assistant",
    content: acc.answer || "🔧 Đang thực thi công cụ MCP...",
    tool_calls: [...acc.tools],
    pending_approvals: [...acc.pending],
    structured_valid: acc.structValid,
    schema_errors: [...acc.schemaErrors],
  };
}
