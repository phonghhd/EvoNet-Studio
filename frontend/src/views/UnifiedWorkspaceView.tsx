import type { VNode } from "preact";
import { useCallback, useEffect, useMemo, useRef, useState } from "preact/hooks";
import { Badge, CitationAccordion, MarkdownView } from "../components/ui";
import { useI18n } from "../i18n/translations";
import { apiDelete, apiGet, apiPost, apiUpload, copyToClipboard, showToast, streamPostSSE } from "../lib/api";
import type {
  ChatConfig,
  ChatMessage,
  ChatSessionDetail,
  ChatSessionSummary,
  CitationItem,
  EnterpriseTenant,
  LoadedModelInfo,
  PromptTemplate,
  RagStats,
  StudioBridge,
  VisionImageAttachment,
  WorkspaceMessage,
  WorkspaceRecord,
  WorkspaceSession,
} from "../types";

const JSON_SCHEMA_PRESETS: Record<string, { label: string; name: string; schema: string }> = {
  summary: {
    label: "📋 Tóm tắt",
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
    label: "📄 Hợp đồng",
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
    label: "🛡️ Rủi ro NĐ13",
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

const ROLE_PRESETS: Record<string, { label: string; prompt: string; enableRag?: boolean }> = {
  general: {
    label: "🤖 Trợ lý đa năng",
    prompt: "Bạn là trợ lý AI chuyên nghiệp, trả lời chính xác, rõ ràng và súc tích bằng Markdown.",
  },
  coder: {
    label: "💻 Lập trình viên",
    prompt: "Bạn là kỹ sư phần mềm cao cấp. Viết mã sạch, an toàn, có chú thích ngắn gọn và giải thích giải pháp rõ ràng.",
  },
  reasoning: {
    label: "🧠 Suy luận sâu",
    prompt: "Hãy suy luận từng bước thật chặt chẽ, kiểm chứng logic và trình bày kết luận rõ ràng.",
  },
  translate: {
    label: "🌐 Dịch thuật",
    prompt: "Bạn là biên dịch viên chuyên nghiệp. Dịch tự nhiên, chuẩn thuật ngữ chuyên ngành và giữ nguyên ngữ cảnh.",
  },
  summarize: {
    label: "📄 Tóm tắt",
    prompt: "Tóm tắt nội dung thành các gạch đầu dòng ngắn gọn, nổi bật các ý chính và con số quan trọng.",
  },
  rag: {
    label: "📚 Hỏi đáp RAG",
    prompt: "Trả lời trung thực dựa trên tài liệu nội bộ RAG được cung cấp và nêu rõ nguồn trích dẫn [1], [2].",
    enableRag: true,
  },
};

function parseFiniteNum(raw: string, fallback: number): number {
  const s = raw.trim();
  if (!s) return fallback;
  const n = Number(s);
  return Number.isFinite(n) ? n : fallback;
}

export function UnifiedWorkspaceView({ bridge = {} }: { bridge?: StudioBridge }): VNode {
  const { t } = useI18n();
  const isEnterprise = typeof window !== "undefined" && window.evoEdition === "Enterprise";

  // Top-level tabs: Unified AI Workspace vs Full Model Runner & LoRA Lab
  const [activeTab, setActiveTab] = useState<"unified-chat" | "model-runner">("unified-chat");
  const runnerHostRef = useRef<HTMLDivElement | null>(null);
  const runnerMountedRef = useRef(false);

  // Left Rail state (Chat Sessions vs Persistent SQLite Workspaces)
  const [railOpen, setRailOpen] = useState(true);
  const [railMode, setRailMode] = useState<"chat" | "workspace">("chat");
  const [sessionFilter, setSessionFilter] = useState("");
  const [chatSessions, setChatSessions] = useState<ChatSessionSummary[]>([]);
  const [activeChatId, setActiveChatId] = useState("");

  // SQLite Workspaces state
  const [workspaces, setWorkspaces] = useState<WorkspaceRecord[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState("mac_dinh");
  const [wsSessions, setWsSessions] = useState<WorkspaceSession[]>([]);
  const [activeWsSessionId, setActiveWsSessionId] = useState("");
  const [newWsName, setNewWsName] = useState("");
  const [lastDpoPath, setLastDpoPath] = useState("outputs/workspace_dpo_dataset.jsonl");

  // Messages & Streaming
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState(() => bridge.initialPrompt?.starter_message || "");
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const feedEndRef = useRef<HTMLDivElement | null>(null);

  // Inline DPO Correction state (indexed by message index)
  const [editingIdx, setEditingIdx] = useState<number | null>(null);
  const [correctionText, setCorrectionText] = useState("");

  // Capabilities & Composer Toggles
  const [enableRag, setEnableRag] = useState(() => Boolean(bridge.initialEnableRag));
  const [enableMemgpt, setEnableMemgpt] = useState(false);
  const [enableMcpTools, setEnableMcpTools] = useState(false);
  const [tenants, setTenants] = useState<EnterpriseTenant[]>([]);
  const [selectedTenantId, setSelectedTenantId] = useState("");
  const [ragStats, setRagStats] = useState<RagStats | null>(null);
  const [uploadingDoc, setUploadingDoc] = useState(false);
  const [draggingFile, setDraggingFile] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Track #4: Multimodal Vision Images & Structured Outputs JSON Schema
  const [visionImages, setVisionImages] = useState<VisionImageAttachment[]>([]);
  const visionInputRef = useRef<HTMLInputElement | null>(null);
  const [enableSchema, setEnableSchema] = useState(false);
  const [schemaName, setSchemaName] = useState("document_summary");
  const [schemaText, setSchemaText] = useState(JSON_SCHEMA_PRESETS.summary.schema);

  // Model & Generation Params Drawer
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [promptsOpen, setPromptsOpen] = useState(false);
  const [promptTemplates, setPromptTemplates] = useState<PromptTemplate[]>([]);
  const [activePreset, setActivePreset] = useState("general");
  const [loadedModel, setLoadedModel] = useState<LoadedModelInfo>({ backend: "edge", model: "micro-core-edge" });
  const [backend, setBackend] = useState("edge");
  const [modelPath, setModelPath] = useState("micro-core-edge");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [systemPrompt, setSystemPrompt] = useState(
    () => bridge.initialPrompt?.system_prompt || ROLE_PRESETS.general.prompt
  );
  const [temperature, setTemperature] = useState("0.7");
  const [topP, setTopP] = useState("0.9");
  const [maxTokens, setMaxTokens] = useState("1024");
  const [repPenalty, setRepPenalty] = useState("1.1");
  const [connecting, setConnecting] = useState(false);

  const notify = useCallback(
    (msg: string, kind: "info" | "ok" | "warn" | "error" = "info") => {
      if (bridge.toast) bridge.toast(msg, kind);
      else showToast(msg, kind);
    },
    [bridge]
  );

  // Cleanly abort any in-flight SSE stream on unmount
  useEffect(() => {
    return () => {
      if (abortRef.current) {
        try {
          abortRef.current.abort();
        } catch {
          // ignore
        }
      }
    };
  }, []);

  // Scroll to bottom smoothly when messages update
  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, streaming]);

  // Lazily mount the full Model Runner Catalog & LoRA Lab when user selects Tab 2
  useEffect(() => {
    if (activeTab === "model-runner" && runnerHostRef.current && !runnerMountedRef.current && bridge.renderModelRunnerLab) {
      runnerMountedRef.current = true;
      void bridge.renderModelRunnerLab(runnerHostRef.current);
    }
  }, [activeTab, bridge]);

  const loadChatSessions = useCallback(async () => {
    try {
      const res = await apiGet<{ sessions?: ChatSessionSummary[] }>("/api/chat/sessions");
      setChatSessions(res.sessions || []);
    } catch {
      // ignore initial error
    }
  }, []);

  const loadWorkspaces = useCallback(async () => {
    try {
      const res = await apiGet<{ workspaces?: WorkspaceRecord[] }>("/api/workspaces");
      const list = res.workspaces || [];
      setWorkspaces(list);
      const nextWid =
        list.find((w) => (w.ma_workspace || w.id) === activeWorkspaceId)?.ma_workspace ||
        list[0]?.ma_workspace ||
        list[0]?.id ||
        "mac_dinh";
      setActiveWorkspaceId(nextWid);
      const sRes = await apiGet<{ sessions?: WorkspaceSession[] }>(
        `/api/workspaces/sessions?workspace_id=${encodeURIComponent(nextWid)}`
      );
      setWsSessions(sRes.sessions || []);
    } catch {
      // ignore
    }
  }, [activeWorkspaceId]);

  const refreshRagStats = useCallback(async () => {
    try {
      const st = await apiGet<RagStats>("/api/rag/stats");
      setRagStats(st);
    } catch {
      // ignore
    }
  }, []);

  // Hydrate model config, sessions, RAG stats, prompt library, and enterprise tenants
  useEffect(() => {
    let alive = true;
    const init = async () => {
      try {
        const [cfgRes, prmRes] = await Promise.all([
          apiGet<{ config?: ChatConfig; loaded?: LoadedModelInfo }>("/api/chat/config"),
          apiGet<{ prompts?: PromptTemplate[] }>("/api/prompts").catch(() => ({ prompts: [] })),
        ]);
        if (!alive) return;
        const cfg = cfgRes.config || {};
        const loaded = cfgRes.loaded || {};
        setLoadedModel({
          backend: loaded.backend && loaded.backend !== "none" ? loaded.backend : cfg.backend || "edge",
          model: loaded.model || cfg.model_path || "micro-core-edge",
          lora_path: loaded.lora_path || "",
        });
        if (cfg.backend) setBackend(cfg.backend);
        if (cfg.model_path) setModelPath(cfg.model_path);
        if (cfg.base_url) setBaseUrl(cfg.base_url);
        if (cfg.system_prompt && !bridge.initialPrompt?.system_prompt) {
          setSystemPrompt(cfg.system_prompt);
        }
        if (cfg.temperature !== undefined) setTemperature(String(cfg.temperature));
        if (cfg.max_tokens !== undefined) setMaxTokens(String(cfg.max_tokens));
        setPromptTemplates(prmRes.prompts || []);
      } catch {
        // fallback defaults
      }
      if (!alive) return;
      await Promise.all([loadChatSessions(), loadWorkspaces(), refreshRagStats()]);
      if (isEnterprise && alive) {
        try {
          const tRes = await apiGet<{ tenants?: EnterpriseTenant[] }>("/api/enterprise/my-tenants");
          if (alive) setTenants(tRes.tenants || []);
        } catch {
          // ignore if unauthorized
        }
      }
    };
    void init();
    return () => {
      alive = false;
    };
  }, [bridge.initialPrompt, isEnterprise, loadChatSessions, loadWorkspaces, refreshRagStats]);

  const openChatSession = async (cid: string) => {
    try {
      const res = await apiGet<{ session?: ChatSessionDetail }>(`/api/chat/sessions/${encodeURIComponent(cid)}`);
      const sess = res.session;
      if (!sess) return;
      setRailMode("chat");
      setActiveChatId(cid);
      setMessages(sess.messages || []);
      if (sess.system_prompt) setSystemPrompt(sess.system_prompt);
      if (sess.tenant_id !== undefined) setSelectedTenantId(sess.tenant_id || "");
      setEditingIdx(null);
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const createNewChat = async () => {
    try {
      const res = await apiPost<{ session?: { chat_id?: string } }>("/api/chat/sessions", {
        title: "Cuộc trò chuyện mới",
        system_prompt: systemPrompt.trim(),
        tenant_id: selectedTenantId,
      });
      const cid = res.session?.chat_id || "";
      setRailMode("chat");
      setActiveChatId(cid);
      setMessages([]);
      setEditingIdx(null);
      await loadChatSessions();
      notify("Đã tạo cuộc trò chuyện mới!", "ok");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const deleteChatSession = async (cid: string) => {
    try {
      await apiDelete(`/api/chat/sessions/${encodeURIComponent(cid)}`);
      if (activeChatId === cid) {
        setActiveChatId("");
        setMessages([]);
      }
      await loadChatSessions();
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const loadWorkspaceMessages = async (sid: string) => {
    setActiveWsSessionId(sid);
    if (!sid) {
      setMessages([]);
      return;
    }
    try {
      const res = await apiGet<{ messages?: WorkspaceMessage[] }>(
        `/api/workspaces/messages?session_id=${encodeURIComponent(sid)}`
      );
      const mapped: ChatMessage[] = (res.messages || []).map((m) => ({
        role: m.vai_tro === "user" || m.role === "user" ? "user" : "assistant",
        content: m.noi_dung || m.content || "",
        rating: (m.danh_gia || m.rating || "") as "up" | "down" | "",
        workspace_msg_id: m.id || m.id_tin_nhan,
      }));
      setMessages(mapped);
      setEditingIdx(null);
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const selectWorkspace = async (wid: string) => {
    setActiveWorkspaceId(wid);
    try {
      const sRes = await apiGet<{ sessions?: WorkspaceSession[] }>(
        `/api/workspaces/sessions?workspace_id=${encodeURIComponent(wid)}`
      );
      const list = sRes.sessions || [];
      setWsSessions(list);
      const firstId = list[0]?.ma_phien || list[0]?.id || "";
      await loadWorkspaceMessages(firstId);
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const createWorkspace = async () => {
    const clean = newWsName.trim();
    if (!clean) return;
    try {
      await apiPost("/api/workspaces", { name: clean });
      setNewWsName("");
      notify(`Đã tạo workspace '${clean}'`, "ok");
      await loadWorkspaces();
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const createWsSession = async () => {
    try {
      const res = await apiPost<{ ma_phien?: string; id?: string }>("/api/workspaces/sessions", {
        workspace_id: activeWorkspaceId || "mac_dinh",
        title: `Phiên ${new Date().toLocaleTimeString()}`,
      });
      const sid = res.ma_phien || res.id || "";
      await selectWorkspace(activeWorkspaceId || "mac_dinh");
      if (sid) await loadWorkspaceMessages(sid);
      notify("Đã tạo phiên Workspace SQLite mới!", "ok");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const exportWorkspaceDpo = async () => {
    try {
      const res = await apiPost<{ duong_dan?: string }>("/api/workspaces/export-dpo", {
        workspace_id: activeWorkspaceId || null,
      });
      if (res.duong_dan) setLastDpoPath(res.duong_dan);
      notify("Đã xuất DPO dataset từ Workspace!", "ok");
      if (bridge.downloadFile && res.duong_dan) {
        void bridge.downloadFile(res.duong_dan);
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const handleAttachFiles = async (files: FileList | File[]) => {
    const arr = Array.from(files);
    if (!arr.length) return;
    setUploadingDoc(true);
    try {
      for (const file of arr) {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("chunk_size", "300");
        const res = await apiUpload<{ chunks?: number; format?: string; ocr_used?: boolean }>("/api/rag/upload", fd);
        notify(
          `📎 Đã nạp '${file.name}' vào .vaidb (${res.chunks ?? 0} chunks${res.ocr_used ? " • OCR" : ""}) & tự bật RAG!`,
          "ok"
        );
      }
      setEnableRag(true);
      await refreshRagStats();
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setUploadingDoc(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleAttachVisionImages = async (files: FileList | File[]) => {
    const arr = Array.from(files).filter((f) => f.type.startsWith("image/"));
    if (!arr.length) {
      notify("Vui lòng chọn tệp ảnh PNG, JPEG, WEBP hoặc GIF.", "warn");
      return;
    }
    const remaining = Math.max(0, 4 - visionImages.length);
    if (remaining <= 0) {
      notify("Tối đa 4 ảnh Vision mỗi lượt gửi.", "warn");
      return;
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
    if (nextImgs.length > 0) {
      setVisionImages((prev) => [...prev, ...nextImgs].slice(0, 4));
      notify(`🖼️ Đã đính kèm ${nextImgs.length} ảnh Vision!`, "ok");
    }
    if (visionInputRef.current) visionInputRef.current.value = "";
  };

  const parseActiveSchema = (): Record<string, unknown> | null => {
    if (!enableSchema) return null;
    try {
      const parsed = JSON.parse(schemaText);
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
        return parsed as Record<string, unknown>;
      }
      notify("JSON Schema phải là một JSON object hợp lệ.", "error");
      return null;
    } catch (err) {
      notify(`JSON Schema lỗi cú pháp: ${err instanceof Error ? err.message : String(err)}`, "error");
      return null;
    }
  };

  const handleConnectModel = async () => {
    setConnecting(true);
    try {
      const r = await apiPost<{ status?: string; loaded?: LoadedModelInfo; config?: ChatConfig }>("/api/chat/load", {
        backend,
        model_path: modelPath.trim() || "micro-core-edge",
        base_url: baseUrl.trim(),
        api_key: apiKey.trim(),
        save_config: true,
        system_prompt: systemPrompt.trim(),
        temperature: parseFiniteNum(temperature, 0.7),
        max_tokens: parseFiniteNum(maxTokens, 1024),
      });
      if (r.loaded) setLoadedModel(r.loaded);
      setApiKey("");
      notify(r.status || "Đã lưu & kết nối model thành công!", "ok");
      setDrawerOpen(false);
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setConnecting(false);
    }
  };

  const handleRateMessage = async (idx: number, rating: "up" | "down", corrected?: string) => {
    const targetMsg = messages[idx];
    if (!targetMsg) return;
    try {
      if (railMode === "workspace" && targetMsg.workspace_msg_id) {
        await apiPost("/api/workspaces/feedback", {
          message_id: targetMsg.workspace_msg_id,
          rating,
          ...(corrected ? { corrected_answer: corrected } : {}),
        });
      } else if (activeChatId) {
        await apiPost(`/api/chat/sessions/${encodeURIComponent(activeChatId)}/feedback`, {
          message_index: idx,
          rating,
          ...(corrected ? { corrected_answer: corrected } : {}),
        });
      } else {
        notify("Hãy lưu trong phiên Chat hoặc Workspace để ghi nhận DPO.", "warn");
        return;
      }
      setMessages((prev) => prev.map((m, i) => (i === idx ? { ...m, rating } : m)));
      setEditingIdx(null);
      setCorrectionText("");
      notify(corrected ? "✅ Đã lưu cặp sửa (Chosen) vào DPO!" : `Đã ghi nhận đánh giá ${rating === "up" ? "👍" : "👎"}!`, "ok");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const handleSend = async (explicitText?: string) => {
    if (streaming) return;
    const text = (explicitText ?? draft).trim();
    if (!text) return;
    setDraft("");

    // Mode A: Persistent SQLite Workspace message flow
    if (railMode === "workspace") {
      setStreaming(true);
      try {
        let sid = activeWsSessionId;
        if (!sid) {
          const created = await apiPost<{ ma_phien?: string; id?: string }>("/api/workspaces/sessions", {
            workspace_id: activeWorkspaceId || "mac_dinh",
            title: text.slice(0, 36),
          });
          sid = created.ma_phien || created.id || "";
          setActiveWsSessionId(sid);
        }
        await apiPost("/api/workspaces/messages", { session_id: sid, message: text });
        await selectWorkspace(activeWorkspaceId || "mac_dinh");
        if (sid) await loadWorkspaceMessages(sid);
      } catch (err) {
        notify(err instanceof Error ? err.message : String(err), "error");
      } finally {
        setStreaming(false);
      }
      return;
    }

    const activeSchema = parseActiveSchema();
    if (enableSchema && !activeSchema) return;
    const attachedImages = [...visionImages];
    setVisionImages([]);

    // Mode B: Enterprise Native Multi-Step ReAct MCP Tool-Calling Stream (SSE)
    if (isEnterprise && enableMcpTools) {
      setStreaming(true);
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      const liveTools: Array<{
        tool: string;
        name?: string;
        arguments?: Record<string, unknown>;
        status?: string;
        approval_id?: string;
      }> = [];
      let liveAnswer = "";
      let livePending: string[] = [];
      let liveStructValid: boolean | null = null;
      let liveSchemaErrors: string[] = [];

      setMessages((prev) => [
        ...prev,
        { role: "user", content: text, images: attachedImages.length ? attachedImages : undefined },
        { role: "assistant", content: "🔧 Đang khởi chạy vòng lặp Native ReAct MCP..." },
      ]);
      try {
        await streamPostSSE(
          "/api/enterprise/agents/tool-chat/stream",
          {
            message: text,
            tenant_id: selectedTenantId || null,
            max_steps: 4,
            images: attachedImages,
            response_schema: activeSchema,
            response_schema_name: schemaName,
          },
          (ev, d) => {
            if (ev === "tool_call") {
              liveTools.push({
                tool: String(d.name || "tool"),
                name: String(d.name || "tool"),
                arguments: (d.arguments as Record<string, unknown>) || {},
                status: "running",
              });
            } else if (ev === "tool_result") {
              const idx = liveTools.findIndex((x) => x.name === String(d.name || "") && x.status === "running");
              if (idx >= 0) {
                liveTools[idx] = {
                  ...liveTools[idx],
                  status: String(d.status || "ok"),
                  approval_id: typeof d.approval_id === "string" ? d.approval_id : undefined,
                };
              } else {
                liveTools.push({
                  tool: String(d.name || "tool"),
                  status: String(d.status || "ok"),
                  approval_id: typeof d.approval_id === "string" ? d.approval_id : undefined,
                });
              }
            } else if (ev === "hitl_pending") {
              const aid = String(d.approval_id || "");
              if (aid && !livePending.includes(aid)) livePending.push(aid);
            } else if (ev === "token") {
              if (d.delta !== undefined) liveAnswer += String(d.delta);
              else if (d.text !== undefined) liveAnswer = String(d.text);
            } else if (ev === "done") {
              if (typeof d.answer === "string") liveAnswer = d.answer;
              if (Array.isArray(d.pending_approvals)) livePending = d.pending_approvals.map(String);
              if (typeof d.structured_valid === "boolean") liveStructValid = d.structured_valid;
              if (Array.isArray(d.schema_errors)) liveSchemaErrors = d.schema_errors.map(String);
            } else if (ev === "error") {
              throw new Error(String(d.error || "MCP Stream Error"));
            }
            setMessages((prev) => {
              const next = [...prev];
              next[next.length - 1] = {
                role: "assistant",
                content: liveAnswer || "🔧 Đang thực thi công cụ MCP...",
                tool_calls: [...liveTools],
                pending_approvals: [...livePending],
                structured_valid: liveStructValid,
                schema_errors: liveSchemaErrors,
              };
              return next;
            });
          },
          ctrl.signal
        );
      } catch (err) {
        if (!(err instanceof Error && err.name === "AbortError")) {
          const emsg = err instanceof Error ? err.message : String(err);
          setMessages((prev) => {
            const next = [...prev];
            next[next.length - 1] = { role: "assistant", content: `❌ ${emsg}` };
            return next;
          });
          notify(emsg, "error");
        }
      } finally {
        setStreaming(false);
        abortRef.current = null;
      }
      return;
    }

    // Mode C: Primary Streaming SSE Chat (with Vision + Structured JSON Schema + RAG + Citations + Trace + DLP)
    let cid = activeChatId;
    if (!cid) {
      try {
        const created = await apiPost<{ session?: { chat_id?: string } }>("/api/chat/sessions", {
          title: text.slice(0, 42),
          system_prompt: systemPrompt.trim(),
          tenant_id: selectedTenantId,
        });
        cid = created.session?.chat_id || "";
        setActiveChatId(cid);
      } catch {
        // continue stateless if session creation fails
      }
    }

    const histPayload = messages.slice(-12).map((m) => ({ role: m.role, content: m.content }));
    setMessages((prev) => [
      ...prev,
      { role: "user", content: text, images: attachedImages.length ? attachedImages : undefined },
      { role: "assistant", content: "" },
    ]);
    setStreaming(true);
    const ctrl = new AbortController();
    abortRef.current = ctrl;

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
        {
          message: text,
          history: histPayload,
          chat_id: cid || undefined,
          tenant_id: selectedTenantId || undefined,
          enable_memgpt: enableMemgpt,
          enable_rag: enableRag,
          show_speed: !activeSchema,
          system_prompt: systemPrompt.trim(),
          temperature: parseFiniteNum(temperature, 0.7),
          top_p: parseFiniteNum(topP, 0.9),
          max_tokens: parseFiniteNum(maxTokens, 1024),
          repetition_penalty: parseFiniteNum(repPenalty, 1.1),
          images: attachedImages,
          response_schema: activeSchema,
          response_schema_name: schemaName,
        },
        (ev, d) => {
          if (ev === "token") {
            if (d.delta !== undefined) finalAnswer += String(d.delta);
            else if (d.text !== undefined) finalAnswer = String(d.text);
            setMessages((prev) => {
              const next = [...prev];
              if (next.length > 0) {
                next[next.length - 1] = { ...next[next.length - 1], content: finalAnswer };
              }
              return next;
            });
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
        ctrl.signal
      );

      if (streamErr) throw streamErr;

      const sec = Math.max(0.05, (performance.now() - t0) / 1000);
      const estTok = Math.max(1, Math.round(finalAnswer.split(/\s+/).filter(Boolean).length * 1.3));
      const speedLabel = `⚡ ${(estTok / sec).toFixed(1)} tok/s • ${sec.toFixed(1)}s`;

      setMessages((prev) => {
        const next = [...prev];
        if (next.length > 0) {
          next[next.length - 1] = {
            role: "assistant",
            content: finalAnswer || "(Trống)",
            citations,
            trace_id: traceId || undefined,
            dlp_action: dlpAction || undefined,
            speed_label: speedLabel,
            model: loadedModel.model,
            structured_valid: structuredValid,
            schema_errors: schemaErrors,
          };
        }
        return next;
      });
      await loadChatSessions();
    } catch (err) {
      if (err instanceof Error && err.name === "AbortError") {
        setMessages((prev) => {
          const next = [...prev];
          if (next.length > 0) {
            next[next.length - 1] = {
              role: "assistant",
              content: finalAnswer || "(Đã dừng bởi người dùng)",
              speed_label: "⏹ Đã dừng",
            };
          }
          return next;
        });
      } else {
        const emsg = err instanceof Error ? err.message : String(err);
        setMessages((prev) => {
          const next = [...prev];
          if (next.length > 0) {
            next[next.length - 1] = { role: "assistant", content: `❌ ${emsg}` };
          }
          return next;
        });
        notify(emsg, "error");
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  };

  const filteredSessions = useMemo(() => {
    const q = sessionFilter.trim().toLowerCase();
    if (!q) return chatSessions;
    return chatSessions.filter((s) => s.title.toLowerCase().includes(q));
  }, [chatSessions, sessionFilter]);

  const ragDocCount = Number(ragStats?.total_docs ?? 0);
  const ragChunkCount = Number(ragStats?.total_chunks ?? 0);
  const ragIsDense = ragStats?.embedding_status?.mode === "dense";

  return (
    <div class="u-ws-root" data-preact-root="1">
      {/* Top 2-Tab Navigation: Unified AI Workspace | Full Model Runner & LoRA Lab */}
      <div class="subtabs u-ws-top-tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "unified-chat" ? "true" : "false"}
          aria-controls="sub-unified-chat"
          class={`subtab-btn${activeTab === "unified-chat" ? " active" : ""}`}
          data-sub="unified-chat"
          onClick={() => setActiveTab("unified-chat")}
        >
          {t("ws.tab.workspace")}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "model-runner" ? "true" : "false"}
          aria-controls="sub-model-runner"
          class={`subtab-btn${activeTab === "model-runner" ? " active" : ""}`}
          data-sub="model-runner"
          onClick={() => setActiveTab("model-runner")}
        >
          {t("ws.tab.runner")}
        </button>
      </div>

      {/* TAB 1: UNIFIED AI WORKSPACE */}
      <div
        class={`subpanel${activeTab === "unified-chat" ? " active" : ""}`}
        id="sub-unified-chat"
        role="tabpanel"
        aria-hidden={activeTab === "unified-chat" ? "false" : "true"}
      >
        <div class={`uw-shell${railOpen ? "" : " rail-collapsed"}`}>
          {/* Left Session / Workspace Rail */}
          <aside class="uw-rail card" aria-label="Chat history and workspaces">
            <div class="uw-rail-mode" role="group">
              <button
                type="button"
                class={`uw-mode-pill${railMode === "chat" ? " active" : ""}`}
                id="btn-uw-mode-chat"
                onClick={() => {
                  setRailMode("chat");
                  setEditingIdx(null);
                }}
              >
                {t("ws.mode.chat")}
              </button>
              <button
                type="button"
                class={`uw-mode-pill${railMode === "workspace" ? " active" : ""}`}
                id="btn-uw-mode-ws"
                onClick={() => {
                  setRailMode("workspace");
                  void loadWorkspaces();
                }}
              >
                {t("ws.mode.dpo")}
              </button>
            </div>

            {railMode === "chat" ? (
              <>
                <button type="button" class="btn btn-ok btn-sm uw-full-btn" id="btn-uw-new-chat" onClick={() => void createNewChat()}>
                  {t("ws.new_chat")}
                </button>
                <input
                  type="search"
                  class="uw-rail-search"
                  placeholder={t("ws.search_sessions")}
                  value={sessionFilter}
                  onInput={(e) => setSessionFilter((e.currentTarget as HTMLInputElement).value)}
                />
                <div class="uw-sess-list">
                  {filteredSessions.length === 0 ? (
                    <div class="subtitle uw-empty-rail">{t("ws.empty_sessions")}</div>
                  ) : (
                    filteredSessions.map((s) => (
                      <div
                        key={s.chat_id}
                        class={`chat-sess-item${s.chat_id === activeChatId ? " active" : ""}`}
                        onClick={() => void openChatSession(s.chat_id)}
                      >
                        <div class="chat-sess-title" title={s.title}>
                          {s.title}
                        </div>
                        <div class="uw-sess-meta">
                          <span class="subtitle">{s.message_count ?? 0}</span>
                          <button
                            type="button"
                            class="btn-del-chat-sess"
                            title="Xóa"
                            onClick={(ev) => {
                              ev.stopPropagation();
                              void deleteChatSession(s.chat_id);
                            }}
                          >
                            ✕
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </>
            ) : (
              <div class="uw-ws-pane">
                <div class="uw-ws-create">
                  <input
                    type="text"
                    placeholder={t("ws.new_ws_placeholder")}
                    value={newWsName}
                    onInput={(e) => setNewWsName((e.currentTarget as HTMLInputElement).value)}
                  />
                  <button type="button" class="btn btn-ok btn-sm" onClick={() => void createWorkspace()}>
                    ➕
                  </button>
                </div>

                <label for="uw-ws-select">Workspace (SQLite)</label>
                <select
                  id="uw-ws-select"
                  value={activeWorkspaceId}
                  onChange={(e) => void selectWorkspace((e.currentTarget as HTMLSelectElement).value)}
                >
                  {workspaces.map((w) => {
                    const id = w.ma_workspace || w.id || "mac_dinh";
                    return (
                      <option key={id} value={id}>
                        {w.ten || w.name || id}
                      </option>
                    );
                  })}
                </select>

                <div class="uw-ws-btns">
                  <button type="button" class="btn btn-ok btn-sm" onClick={() => void createWsSession()}>
                    {t("ws.new_session")}
                  </button>
                  <button type="button" class="btn btn-outline btn-sm" onClick={() => void exportWorkspaceDpo()}>
                    {t("ws.export_dpo")}
                  </button>
                </div>

                <div class="uw-sess-list">
                  {wsSessions.length === 0 ? (
                    <div class="subtitle uw-empty-rail">{t("ws.empty_sessions")}</div>
                  ) : (
                    wsSessions.map((s) => {
                      const sid = s.ma_phien || s.id || "";
                      return (
                        <div
                          key={sid}
                          class={`chat-sess-item${sid === activeWsSessionId ? " active" : ""}`}
                          onClick={() => void loadWorkspaceMessages(sid)}
                        >
                          <div class="chat-sess-title">{s.tieu_de || s.title || sid}</div>
                        </div>
                      );
                    })
                  )}
                </div>
                {bridge.downloadFile && (
                  <button
                    type="button"
                    class="btn btn-outline btn-sm uw-full-btn"
                    onClick={() => bridge.downloadFile && void bridge.downloadFile(lastDpoPath)}
                  >
                    ⬇️ Tải DPO (.jsonl)
                  </button>
                )}
              </div>
            )}
          </aside>

          {/* Main Unified Conversation Stage */}
          <section
            class={`uw-stage card${draggingFile ? " is-dragging" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDraggingFile(true);
            }}
            onDragLeave={() => setDraggingFile(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDraggingFile(false);
              if (e.dataTransfer?.files?.length) {
                void handleAttachFiles(e.dataTransfer.files);
              }
            }}
          >
            {draggingFile && (
              <div class="uw-drop-overlay">
                <div class="uw-drop-box">{t("ws.drop_hint")}</div>
              </div>
            )}

            {/* Compact Model + Prompt + Settings Top Bar */}
            <header class="uw-header">
              <div class="uw-header-left">
                <button
                  type="button"
                  class="btn btn-sm btn-outline"
                  title="Toggle history rail"
                  onClick={() => setRailOpen((v) => !v)}
                >
                  ☰
                </button>
                <button
                  type="button"
                  class="uw-model-pill"
                  id="btn-uw-model-pill"
                  onClick={() => setDrawerOpen(true)}
                >
                  <span class="uw-dot-ok" aria-hidden="true" />
                  <strong>{loadedModel.model || "micro-core-edge"}</strong>
                  <span class="uw-pill-sub">({loadedModel.backend || "edge"})</span>
                  {loadedModel.lora_path && <Badge tone="accent" compact>🧩 LoRA</Badge>}
                </button>
                {ragChunkCount > 0 && (
                  <Badge tone={ragIsDense ? "ok" : "info"} compact>
                    📚 {ragDocCount} docs • {ragChunkCount} chunks
                  </Badge>
                )}
              </div>

              <div class="uw-header-right">
                <div class="uw-popover-wrap">
                  <button
                    type="button"
                    class="btn btn-sm btn-outline"
                    id="btn-uw-prompts"
                    onClick={() => setPromptsOpen((v) => !v)}
                  >
                    {t("ws.prompt_lib")}
                  </button>
                  {promptsOpen && (
                    <div class="uw-popover card">
                      <div class="u-card-head">
                        <strong>📚 Thư viện Prompt Phòng ban</strong>
                        <button type="button" class="btn btn-sm btn-outline" onClick={() => setPromptsOpen(false)}>
                          ✕
                        </button>
                      </div>
                      {promptTemplates.length === 0 ? (
                        <div class="subtitle">Chưa có mẫu Prompt. Tạo tại mục Agents &amp; DAG → Thư viện Prompt.</div>
                      ) : (
                        <div class="uw-prompt-list">
                          {promptTemplates.slice(0, 8).map((p) => (
                            <button
                              key={p.id}
                              type="button"
                              class="uw-prompt-item"
                              onClick={() => {
                                if (p.system_prompt) setSystemPrompt(p.system_prompt);
                                if (p.starter_message) setDraft(p.starter_message);
                                setPromptsOpen(false);
                                notify(`Đã nạp Prompt '${p.title}'!`, "ok");
                              }}
                            >
                              <strong>{p.title}</strong>
                              <span class="subtitle">{p.department || "Chung"}</span>
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>

                <button
                  type="button"
                  class="btn btn-sm btn-outline"
                  id="btn-uw-settings"
                  onClick={() => setDrawerOpen((v) => !v)}
                >
                  {t("ws.model_settings")}
                </button>
                <button
                  type="button"
                  class="btn btn-sm btn-outline"
                  id="btn-uw-clear"
                  onClick={() => {
                    setMessages([]);
                    setActiveChatId("");
                    setEditingIdx(null);
                  }}
                >
                  {t("ws.clear")}
                </button>
              </div>
            </header>

            {/* Message Feed */}
            <div class="chat-box uw-feed" id="uw-chat-box" data-no-i18n="1">
              {messages.length === 0 ? (
                <div class="uw-welcome">
                  <div class="uw-welcome-badge">✨ EvoNet-Studio v3.0</div>
                  <h3>{t("ws.welcome_title")}</h3>
                  <p class="subtitle">{t("ws.welcome_sub")}</p>
                  <div class="uw-starters">
                    <button
                      type="button"
                      class="uw-starter-card"
                      onClick={() => {
                        setEnableRag(true);
                        void handleSend("Tóm tắt những điểm quan trọng nhất trong kho tài liệu .vaidb hiện tại và kèm trích dẫn nguồn.");
                      }}
                    >
                      <strong>📚 Hỏi đáp Tài liệu .vaidb</strong>
                      <span>Tìm kiếm lai ONNX + FTS5 kèm trích dẫn [1]</span>
                    </button>
                    <button
                      type="button"
                      class="uw-starter-card"
                      onClick={() =>
                        void handleSend("So sánh ưu nhược điểm giữa QLoRA, DoRA và Full Fine-Tuning cho mô hình tiếng Việt 7B.")
                      }
                    >
                      <strong>🚀 Kiến trúc Fine-Tuning</strong>
                      <span>So sánh QLoRA, DoRA, GRPO &amp; VRAM</span>
                    </button>
                    <button
                      type="button"
                      class="uw-starter-card"
                      onClick={() =>
                        void handleSend("Đề xuất checklist bảo vệ dữ liệu cá nhân theo Nghị định 13/2023/NĐ-CP khi triển khai AI nội bộ.")
                      }
                    >
                      <strong>🛡️ Tuân thủ NĐ13 / DLP</strong>
                      <span>Thiết kế AI Privacy Gateway nội bộ</span>
                    </button>
                    <button
                      type="button"
                      class="uw-starter-card"
                      onClick={() => {
                        setActiveTab("model-runner");
                      }}
                    >
                      <strong>⚡ Chọn Model HF / LoRA / Ollama</strong>
                      <span>Mở danh mục Qwen3, Gemma 3, Llama 4 &amp; LoRA</span>
                    </button>
                  </div>
                </div>
              ) : (
                messages.map((m, idx) =>
                  m.role === "user" ? (
                    <div key={idx} class="msg msg-user uw-msg-user">
                      {m.images && m.images.length > 0 && (
                        <div class="uw-vision-msg-thumbs">
                          {m.images.map((img, iIdx) => (
                            <img key={iIdx} src={img.data_url} alt={img.name} class="uw-vision-msg-img" />
                          ))}
                        </div>
                      )}
                      <div>{m.content}</div>
                    </div>
                  ) : (
                    <div key={idx} class="msg msg-bot uw-msg-bot">
                      {m.content ? (
                        <MarkdownView text={m.content} thinkingLabel={t("rag.thinking")} />
                      ) : (
                        <div class="subtitle">⏳ Đang suy luận...</div>
                      )}

                      {m.tool_calls && m.tool_calls.length > 0 && (
                        <div class="u-badge-row u-mt-sm">
                          {m.tool_calls.map((tc, tIdx) => (
                            <Badge key={tIdx} tone={tc.status === "approval_required" ? "warn" : "info"} compact>
                              🔧 {tc.tool} ({tc.status || "ok"})
                            </Badge>
                          ))}
                        </div>
                      )}

                      {m.pending_approvals && m.pending_approvals.length > 0 && (
                        <div class="uw-hitl-alert">
                          <span>⏸️ Chờ phê duyệt HITL: {m.pending_approvals.join(", ")}</span>
                          <button
                            type="button"
                            class="btn btn-sm btn-ok"
                            onClick={() => {
                              if (window.evoApp?.navigate) {
                                void window.evoApp.navigate("enterprise", "ent-ops");
                              }
                            }}
                          >
                            🔐 Mở Hàng đợi Phê duyệt HITL
                          </button>
                        </div>
                      )}

                      <CitationAccordion citations={m.citations} headerLabel={t("rag.citations_header")} />

                      <div class="msg-actions uw-msg-actions">
                        <button
                          type="button"
                          class="btn btn-sm btn-outline"
                          onClick={() => void copyToClipboard(m.content, "Phản hồi AI")}
                        >
                          {t("ws.copy")}
                        </button>
                        <button
                          type="button"
                          class={`btn btn-sm btn-outline btn-ch-rate${m.rating === "up" ? " is-rated-ok" : ""}`}
                          onClick={() => void handleRateMessage(idx, "up")}
                        >
                          {t("ws.rate_up")}
                        </button>
                        <button
                          type="button"
                          class={`btn btn-sm btn-outline btn-ch-rate${m.rating === "down" ? " is-rated-bad" : ""}`}
                          onClick={() => {
                            setEditingIdx(editingIdx === idx ? null : idx);
                            setCorrectionText("");
                          }}
                        >
                          {t("ws.rate_down")}
                        </button>
                        {m.structured_valid === true && (
                          <Badge tone="ok" compact>
                            ✅ JSON Schema Valid
                          </Badge>
                        )}
                        {m.structured_valid === false && (
                          <Badge tone="warn" compact>
                            ⚠️ Schema ({(m.schema_errors || []).length} lỗi)
                          </Badge>
                        )}
                        {m.dlp_action && m.dlp_action !== "allow" && (
                          <Badge tone="warn" compact>
                            🛡️ DLP: {m.dlp_action.toUpperCase()}
                          </Badge>
                        )}
                        {m.trace_id && (
                          <Badge tone="info" compact>
                            🔎 {m.trace_id.slice(0, 12)}
                          </Badge>
                        )}
                        {m.speed_label && <span class="subtitle uw-speed-meta">{m.speed_label}</span>}
                      </div>

                      {editingIdx === idx && (
                        <div class="uw-dpo-box">
                          <textarea
                            rows={2}
                            placeholder="Nhập câu trả lời chuẩn (Chosen) để nạp cặp DPO vào Flywheel..."
                            value={correctionText}
                            onInput={(e) => setCorrectionText((e.currentTarget as HTMLTextAreaElement).value)}
                          />
                          <div class="btn-row">
                            <button
                              type="button"
                              class="btn btn-sm btn-ok"
                              onClick={() => {
                                if (!correctionText.trim()) {
                                  notify("Nhập câu trả lời chuẩn trước khi lưu DPO!", "warn");
                                  return;
                                }
                                void handleRateMessage(idx, "down", correctionText.trim());
                              }}
                            >
                              {t("ws.save_dpo")}
                            </button>
                            <button
                              type="button"
                              class="btn btn-sm btn-outline"
                              onClick={() => setEditingIdx(null)}
                            >
                              ✕
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  )
                )
              )}
              <div ref={feedEndRef} />
            </div>

            {/* Unified Composer with Inline Capabilities & Drag-Drop Attachment */}
            <div class="uw-composer">
              <div class="uw-composer-bar">
                <input
                  ref={fileInputRef}
                  type="file"
                  class="u-sr-file"
                  multiple
                  accept=".pdf,.docx,.xlsx,.pptx,.csv,.tsv,.txt,.md,.json,.jsonl,.png,.jpg,.jpeg,.webp"
                  onChange={(e) => {
                    const files = (e.currentTarget as HTMLInputElement).files;
                    if (files && files.length) void handleAttachFiles(files);
                  }}
                />
                <button
                  type="button"
                  class="uw-tool-pill"
                  id="btn-uw-attach"
                  disabled={uploadingDoc}
                  onClick={() => fileInputRef.current?.click()}
                >
                  {uploadingDoc ? "⏳ Uploading..." : t("ws.attach_doc")}
                </button>
                <input
                  ref={visionInputRef}
                  type="file"
                  class="u-sr-file"
                  multiple
                  accept="image/png,image/jpeg,image/webp,image/gif"
                  onChange={(e) => {
                    const files = (e.currentTarget as HTMLInputElement).files;
                    if (files && files.length) void handleAttachVisionImages(files);
                  }}
                />
                <button
                  type="button"
                  class={`uw-tool-pill${visionImages.length > 0 ? " active" : ""}`}
                  id="btn-uw-vision"
                  onClick={() => visionInputRef.current?.click()}
                >
                  {t("ws.attach_vision")}
                  {visionImages.length > 0 && <span class="uw-pill-count">{visionImages.length}</span>}
                </button>
                <button
                  type="button"
                  class={`uw-tool-pill${enableSchema ? " active" : ""}`}
                  id="uw-toggle-schema"
                  aria-pressed={enableSchema ? "true" : "false"}
                  onClick={() => setEnableSchema((v) => !v)}
                >
                  {t("ws.schema_toggle")}
                </button>
                <button
                  type="button"
                  class={`uw-tool-pill${enableRag ? " active" : ""}`}
                  id="uw-toggle-rag"
                  aria-pressed={enableRag ? "true" : "false"}
                  onClick={() => setEnableRag((v) => !v)}
                >
                  {t("ws.rag_toggle")}
                  {ragChunkCount > 0 && <span class="uw-pill-count">{ragChunkCount}</span>}
                </button>
                <button
                  type="button"
                  class={`uw-tool-pill${enableMemgpt ? " active" : ""}`}
                  id="uw-toggle-memgpt"
                  aria-pressed={enableMemgpt ? "true" : "false"}
                  onClick={() => setEnableMemgpt((v) => !v)}
                >
                  {t("ws.memgpt_toggle")}
                </button>
                {isEnterprise && (
                  <button
                    type="button"
                    class={`uw-tool-pill${enableMcpTools ? " active" : ""}`}
                    id="uw-toggle-mcp"
                    aria-pressed={enableMcpTools ? "true" : "false"}
                    onClick={() => setEnableMcpTools((v) => !v)}
                  >
                    {t("ws.mcp_toggle")}
                  </button>
                )}
                {isEnterprise && tenants.length > 0 && (
                  <select
                    class="uw-tenant-select"
                    aria-label="Tenant RAG"
                    value={selectedTenantId}
                    onChange={(e) => {
                      const nextTid = (e.currentTarget as HTMLSelectElement).value;
                      if (nextTid !== selectedTenantId && messages.length > 0) {
                        setMessages([]);
                        setActiveChatId("");
                        notify(
                          "Đã chuyển Tenant RAG — tự động mở luồng trò chuyện mới để tránh rò rỉ ngữ cảnh liên Tenant.",
                          "info"
                        );
                      }
                      setSelectedTenantId(nextTid);
                    }}
                  >
                    <option value="">🏢 Global RAG</option>
                    {tenants.map((ten) => (
                      <option key={ten.tenant_id} value={ten.tenant_id}>
                        🏢 {ten.name || ten.tenant_id}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              {visionImages.length > 0 && (
                <div class="uw-vision-strip" id="uw-vision-strip">
                  {visionImages.map((img, iIdx) => (
                    <div key={iIdx} class="uw-vision-chip">
                      <img src={img.data_url} alt={img.name} class="uw-vision-thumb" />
                      <span>{img.name}</span>
                      <button
                        type="button"
                        class="btn-del-chat-sess"
                        onClick={() => setVisionImages((prev) => prev.filter((_, j) => j !== iIdx))}
                      >
                        ✕
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {enableSchema && (
                <div class="uw-schema-panel" id="uw-schema-panel">
                  <div class="uw-schema-head">
                    <strong>📐 Structured Output JSON Schema ({schemaName})</strong>
                    <div class="uw-schema-presets">
                      {Object.entries(JSON_SCHEMA_PRESETS).map(([pk, pval]) => (
                        <button
                          key={pk}
                          type="button"
                          class="pg-chip"
                          onClick={() => {
                            setSchemaName(pval.name);
                            setSchemaText(pval.schema);
                          }}
                        >
                          {pval.label}
                        </button>
                      ))}
                    </div>
                  </div>
                  <textarea
                    id="uw-schema-input"
                    class="uw-schema-textarea"
                    rows={4}
                    value={schemaText}
                    onInput={(e) => setSchemaText((e.currentTarget as HTMLTextAreaElement).value)}
                  />
                </div>
              )}

              <div class="uw-input-row">
                <textarea
                  id="uw-input"
                  rows={2}
                  placeholder={t("ws.composer_placeholder")}
                  value={draft}
                  onInput={(e) => setDraft((e.currentTarget as HTMLTextAreaElement).value)}
                  onPaste={(e) => {
                    const items = e.clipboardData?.items;
                    if (!items) return;
                    const imgs: File[] = [];
                    for (let i = 0; i < items.length; i += 1) {
                      if (items[i].type.startsWith("image/")) {
                        const f = items[i].getAsFile();
                        if (f) imgs.push(f);
                      }
                    }
                    if (imgs.length > 0) {
                      e.preventDefault();
                      void handleAttachVisionImages(imgs);
                    }
                  }}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      void handleSend();
                    }
                  }}
                />
                {streaming ? (
                  <button
                    type="button"
                    class="btn btn-danger uw-send-btn"
                    id="btn-uw-stop"
                    onClick={() => abortRef.current?.abort()}
                  >
                    {t("ws.stop")}
                  </button>
                ) : (
                  <button
                    type="button"
                    class="btn btn-ok uw-send-btn"
                    id="btn-uw-send"
                    onClick={() => void handleSend()}
                  >
                    {t("ws.send")}
                  </button>
                )}
              </div>
            </div>
          </section>

          {/* Slide-Over Model, Gateway & Generation Settings Drawer */}
          {drawerOpen && (
            <div class="uw-drawer-backdrop" onClick={() => setDrawerOpen(false)}>
              <aside
                class="uw-drawer card"
                role="dialog"
                aria-modal="true"
                aria-label={t("ws.drawer_title")}
                onClick={(e) => e.stopPropagation()}
              >
                <div class="u-card-head">
                  <h3>{t("ws.drawer_title")}</h3>
                  <button type="button" class="btn btn-sm btn-outline" onClick={() => setDrawerOpen(false)}>
                    ✕
                  </button>
                </div>

                <div class="pg-filter-chips u-mb-md">
                  {Object.entries(ROLE_PRESETS).map(([k, preset]) => (
                    <button
                      key={k}
                      type="button"
                      class={`pg-chip${activePreset === k ? " active" : ""}`}
                      onClick={() => {
                        setActivePreset(k);
                        setSystemPrompt(preset.prompt);
                        if (preset.enableRag) setEnableRag(true);
                      }}
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>

                <div class="field">
                  <label for="uw-backend">Backend</label>
                  <select
                    id="uw-backend"
                    value={backend}
                    onChange={(e) => setBackend((e.currentTarget as HTMLSelectElement).value)}
                  >
                    <option value="edge">vietnamese-ai Edge Zero-GPU</option>
                    <option value="ollama">Local Ollama (Stream)</option>
                    <option value="vllm">Local vLLM (OpenAI Stream)</option>
                    <option value="gemini">Google Gemini (Stream)</option>
                    <option value="openai">OpenAI (Stream)</option>
                    <option value="transformers">HuggingFace Transformers + LoRA</option>
                  </select>
                </div>

                <div class="field">
                  <label for="uw-model">Model Path / ID</label>
                  <input
                    type="text"
                    id="uw-model"
                    value={modelPath}
                    onInput={(e) => setModelPath((e.currentTarget as HTMLInputElement).value)}
                  />
                </div>

                <div class="form-row">
                  <div>
                    <label for="uw-baseurl">Base URL (tùy chọn)</label>
                    <input
                      type="text"
                      id="uw-baseurl"
                      placeholder="http://127.0.0.1:11434"
                      value={baseUrl}
                      onInput={(e) => setBaseUrl((e.currentTarget as HTMLInputElement).value)}
                    />
                  </div>
                  <div>
                    <label for="uw-apikey">API Key (lưu an toàn)</label>
                    <input
                      type="password"
                      id="uw-apikey"
                      placeholder="Để trống nếu đã lưu..."
                      value={apiKey}
                      onInput={(e) => setApiKey((e.currentTarget as HTMLInputElement).value)}
                    />
                  </div>
                </div>

                <div class="field">
                  <label for="uw-sysprompt">System Prompt</label>
                  <textarea
                    id="uw-sysprompt"
                    rows={3}
                    value={systemPrompt}
                    onInput={(e) => setSystemPrompt((e.currentTarget as HTMLTextAreaElement).value)}
                  />
                </div>

                <div class="form-row">
                  <div>
                    <label for="uw-temp">Temperature</label>
                    <input
                      type="number"
                      id="uw-temp"
                      min={0}
                      max={2}
                      step={0.1}
                      value={temperature}
                      onInput={(e) => setTemperature((e.currentTarget as HTMLInputElement).value)}
                    />
                  </div>
                  <div>
                    <label for="uw-topp">Top-P</label>
                    <input
                      type="number"
                      id="uw-topp"
                      min={0.05}
                      max={1}
                      step={0.05}
                      value={topP}
                      onInput={(e) => setTopP((e.currentTarget as HTMLInputElement).value)}
                    />
                  </div>
                  <div>
                    <label for="uw-maxtok">Max Tokens</label>
                    <input
                      type="number"
                      id="uw-maxtok"
                      min={32}
                      max={8192}
                      step={64}
                      value={maxTokens}
                      onInput={(e) => setMaxTokens((e.currentTarget as HTMLInputElement).value)}
                    />
                  </div>
                  <div>
                    <label for="uw-rep">Rep. Penalty</label>
                    <input
                      type="number"
                      id="uw-rep"
                      min={1}
                      max={2}
                      step={0.05}
                      value={repPenalty}
                      onInput={(e) => setRepPenalty((e.currentTarget as HTMLInputElement).value)}
                    />
                  </div>
                </div>

                <div class="btn-row">
                  <button
                    type="button"
                    class="btn btn-ok"
                    id="btn-uw-connect"
                    disabled={connecting}
                    onClick={() => void handleConnectModel()}
                  >
                    {connecting ? "⏳..." : t("ws.connect_save")}
                  </button>
                  <button
                    type="button"
                    class="btn btn-outline"
                    onClick={() => {
                      setDrawerOpen(false);
                      setActiveTab("model-runner");
                    }}
                  >
                    ⚡ HF Catalog &amp; LoRA Lab
                  </button>
                </div>
              </aside>
            </div>
          )}
        </div>
      </div>

      {/* TAB 2: FULL MODEL RUNNER, HF 2025-2026 CATALOG, PEFT LORA & OLLAMA DISCOVERY */}
      <div
        class={`subpanel${activeTab === "model-runner" ? " active" : ""}`}
        id="sub-model-runner"
        role="tabpanel"
        aria-hidden={activeTab === "model-runner" ? "false" : "true"}
      >
        <div ref={runnerHostRef} id="uw-model-runner-host" />
      </div>
    </div>
  );
}
