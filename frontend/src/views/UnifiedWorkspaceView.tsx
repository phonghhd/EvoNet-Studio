import type { VNode } from "preact";
import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import { ChatComposer } from "../components/workspace/ChatComposer";
import { ChatTranscript } from "../components/workspace/ChatTranscript";
import { ModelSettingsDrawer } from "../components/workspace/ModelSettingsDrawer";
import { useWorkspaceSessions } from "../components/workspace/useWorkspaceSessions";
import { WorkspaceHeader } from "../components/workspace/WorkspaceHeader";
import {
  JSON_SCHEMA_PRESETS,
  ROLE_PRESETS,
  parseFiniteNum,
  parseJsonSchemaText,
  readVisionImageFiles,
  type ModelSettingsForm,
  type SchemaConfigState,
  type StarterCardDef,
} from "../components/workspace/WorkspaceHelpers";
import { WorkspaceSidebar } from "../components/workspace/WorkspaceSidebar";
import { runMcpToolStream, runPrimaryChatStream } from "../components/workspace/workspaceStreams";
import { useI18n } from "../i18n";
import { apiGet, apiPost, apiUpload, showToast } from "../lib/api";
import type {
  ChatConfig,
  ChatMessage,
  EnterpriseTenant,
  LoadedModelInfo,
  PromptTemplate,
  RagStats,
  StudioBridge,
  VisionImageAttachment,
} from "../types";

export function UnifiedWorkspaceView({ bridge = {} }: { bridge?: StudioBridge }): VNode {
  const { t } = useI18n();
  const isEnterprise = typeof window !== "undefined" && window.evoEdition === "Enterprise";

  // Top-level tabs & external runner bridge
  const [activeTab, setActiveTab] = useState<"unified-chat" | "model-runner">("unified-chat");
  const [railOpen, setRailOpen] = useState(true);
  const runnerHostRef = useRef<HTMLDivElement | null>(null);
  const runnerMountedRef = useRef(false);

  // Messages, streaming & inline DPO correction state
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState(() => bridge.initialPrompt?.starter_message || "");
  const [streaming, setStreaming] = useState(false);
  const [dpoEdit, setDpoEdit] = useState<{ idx: number | null; text: string }>({ idx: null, text: "" });
  const abortRef = useRef<AbortController | null>(null);
  const feedEndRef = useRef<HTMLDivElement | null>(null);

  // Capabilities, attachments & JSON Schema state
  const [enableRag, setEnableRag] = useState(() => Boolean(bridge.initialEnableRag));
  const [enableMemgpt, setEnableMemgpt] = useState(false);
  const [enableMcpTools, setEnableMcpTools] = useState(false);
  const [tenants, setTenants] = useState<EnterpriseTenant[]>([]);
  const [selectedTenantId, setSelectedTenantId] = useState("");
  const [ragStats, setRagStats] = useState<RagStats | null>(null);
  const [uploadingDoc, setUploadingDoc] = useState(false);
  const [draggingFile, setDraggingFile] = useState(false);
  const [visionImages, setVisionImages] = useState<VisionImageAttachment[]>([]);
  const [schemaConfig, setSchemaConfig] = useState<SchemaConfigState>({
    enabled: false,
    name: JSON_SCHEMA_PRESETS.summary.name,
    text: JSON_SCHEMA_PRESETS.summary.schema,
  });
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const visionInputRef = useRef<HTMLInputElement | null>(null);

  // Model, prompt templates & settings drawer state
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [promptsOpen, setPromptsOpen] = useState(false);
  const [promptTemplates, setPromptTemplates] = useState<PromptTemplate[]>([]);
  const [activePreset, setActivePreset] = useState("general");
  const [loadedModel, setLoadedModel] = useState<LoadedModelInfo>({ backend: "edge", model: "micro-core-edge" });
  const [connecting, setConnecting] = useState(false);
  const [modelForm, setModelForm] = useState<ModelSettingsForm>(() => ({
    backend: "edge",
    modelPath: "micro-core-edge",
    baseUrl: "",
    apiKey: "",
    systemPrompt: bridge.initialPrompt?.system_prompt || ROLE_PRESETS.general.prompt,
    temperature: "0.7",
    topP: "0.9",
    maxTokens: "1024",
    repPenalty: "1.1",
  }));

  const updateModelForm = useCallback((patch: Partial<ModelSettingsForm>) => {
    setModelForm((prev) => ({ ...prev, ...patch }));
  }, []);

  const notify = useCallback(
    (msg: string, kind: "info" | "ok" | "warn" | "error" = "info") => {
      if (bridge.toast) bridge.toast(msg, kind);
      else showToast(msg, kind);
    },
    [bridge]
  );

  const resetDpoEdit = useCallback(() => setDpoEdit({ idx: null, text: "" }), []);

  const handleSyncSessionMeta = useCallback(
    (meta: { systemPrompt?: string; tenantId?: string }) => {
      if (meta.systemPrompt) updateModelForm({ systemPrompt: meta.systemPrompt });
      if (meta.tenantId !== undefined) setSelectedTenantId(meta.tenantId);
    },
    [updateModelForm]
  );

  const sessions = useWorkspaceSessions({
    selectedTenantId,
    systemPrompt: modelForm.systemPrompt,
    notify,
    downloadFile: bridge.downloadFile,
    onReplaceMessages: setMessages,
    onSyncSessionMeta: handleSyncSessionMeta,
    onResetDpoEdit: resetDpoEdit,
  });

  useEffect(() => {
    return () => {
      try {
        abortRef.current?.abort();
      } catch {
        // ignore
      }
    };
  }, []);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, streaming]);

  useEffect(() => {
    if (activeTab === "model-runner" && runnerHostRef.current && !runnerMountedRef.current && bridge.renderModelRunnerLab) {
      runnerMountedRef.current = true;
      void bridge.renderModelRunnerLab(runnerHostRef.current);
    }
  }, [activeTab, bridge]);

  const refreshRagStats = useCallback(async () => {
    try {
      const st = await apiGet<RagStats>("/api/rag/stats");
      setRagStats(st);
    } catch {
      // ignore
    }
  }, []);

  // Hydrate initial model config, sessions, RAG stats, prompt library & tenants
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
        setModelForm((prev) => ({
          ...prev,
          backend: cfg.backend || prev.backend,
          modelPath: cfg.model_path || prev.modelPath,
          baseUrl: cfg.base_url || prev.baseUrl,
          systemPrompt:
            cfg.system_prompt && !bridge.initialPrompt?.system_prompt ? cfg.system_prompt : prev.systemPrompt,
          temperature: cfg.temperature !== undefined ? String(cfg.temperature) : prev.temperature,
          maxTokens: cfg.max_tokens !== undefined ? String(cfg.max_tokens) : prev.maxTokens,
        }));
        setPromptTemplates(prmRes.prompts || []);
      } catch {
        // fallback defaults
      }
      if (!alive) return;
      await Promise.all([sessions.loadChatSessions(), sessions.loadWorkspaces(), refreshRagStats()]);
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
  }, [bridge.initialPrompt, isEnterprise, refreshRagStats, sessions.loadChatSessions, sessions.loadWorkspaces]);

  const handleAttachFiles = async (files: FileList | File[]) => {
    const arr = Array.from(files);
    if (!arr.length) return;
    setUploadingDoc(true);
    try {
      for (const file of arr) {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("chunk_size", "300");
        const res = await apiUpload<{ chunks?: number; ocr_used?: boolean }>("/api/rag/upload", fd);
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
    try {
      const nextImgs = await readVisionImageFiles(files, visionImages.length, notify);
      if (nextImgs.length > 0) {
        setVisionImages((prev) => [...prev, ...nextImgs].slice(0, 4));
        notify(`🖼️ Đã đính kèm ${nextImgs.length} ảnh Vision!`, "ok");
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      if (visionInputRef.current) visionInputRef.current.value = "";
    }
  };

  const handleConnectModel = async () => {
    setConnecting(true);
    try {
      const r = await apiPost<{ status?: string; loaded?: LoadedModelInfo }>("/api/chat/load", {
        backend: modelForm.backend,
        model_path: modelForm.modelPath.trim() || "micro-core-edge",
        base_url: modelForm.baseUrl.trim(),
        api_key: modelForm.apiKey.trim(),
        save_config: true,
        system_prompt: modelForm.systemPrompt.trim(),
        temperature: parseFiniteNum(modelForm.temperature, 0.7),
        max_tokens: parseFiniteNum(modelForm.maxTokens, 1024),
      });
      if (r.loaded) setLoadedModel(r.loaded);
      updateModelForm({ apiKey: "" });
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
      if (sessions.railMode === "workspace" && targetMsg.workspace_msg_id) {
        await apiPost("/api/workspaces/feedback", {
          message_id: targetMsg.workspace_msg_id,
          rating,
          ...(corrected ? { corrected_answer: corrected } : {}),
        });
      } else if (sessions.activeChatId) {
        await apiPost(`/api/chat/sessions/${encodeURIComponent(sessions.activeChatId)}/feedback`, {
          message_index: idx,
          rating,
          ...(corrected ? { corrected_answer: corrected } : {}),
        });
      } else {
        notify("Hãy lưu trong phiên Chat hoặc Workspace để ghi nhận DPO.", "warn");
        return;
      }
      setMessages((prev) => prev.map((m, i) => (i === idx ? { ...m, rating } : m)));
      resetDpoEdit();
      notify(
        corrected ? "✅ Đã lưu cặp sửa (Chosen) vào DPO!" : `Đã ghi nhận đánh giá ${rating === "up" ? "👍" : "👎"}!`,
        "ok"
      );
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const handleSend = async (explicitText?: string) => {
    if (streaming) return;
    const text = (explicitText ?? draft).trim();
    if (!text) return;
    setDraft("");

    if (sessions.railMode === "workspace") {
      setStreaming(true);
      try {
        let sid = sessions.activeWsSessionId;
        if (!sid) {
          const created = await apiPost<{ ma_phien?: string; id?: string }>("/api/workspaces/sessions", {
            workspace_id: sessions.activeWorkspaceId || "mac_dinh",
            title: text.slice(0, 36),
          });
          sid = created.ma_phien || created.id || "";
          sessions.setActiveWsSessionId(sid);
        }
        await apiPost("/api/workspaces/messages", { session_id: sid, message: text });
        await sessions.selectWorkspace(sessions.activeWorkspaceId || "mac_dinh");
        if (sid) await sessions.loadWorkspaceMessages(sid);
      } catch (err) {
        notify(err instanceof Error ? err.message : String(err), "error");
      } finally {
        setStreaming(false);
      }
      return;
    }

    let activeSchema: Record<string, unknown> | null = null;
    if (schemaConfig.enabled) {
      const parsed = parseJsonSchemaText(schemaConfig.text);
      if (!parsed.ok) {
        notify(parsed.error, "error");
        return;
      }
      activeSchema = parsed.value;
    }

    const attachedImages = [...visionImages];
    setVisionImages([]);
    setStreaming(true);
    const ctrl = new AbortController();
    abortRef.current = ctrl;

    try {
      if (isEnterprise && enableMcpTools) {
        await runMcpToolStream({
          text,
          tenantId: selectedTenantId,
          images: attachedImages,
          activeSchema,
          schemaName: schemaConfig.name,
          signal: ctrl.signal,
          onUpdateMessages: setMessages,
          notify,
        });
      } else {
        await runPrimaryChatStream({
          text,
          history: messages,
          chatId: sessions.activeChatId,
          tenantId: selectedTenantId,
          enableMemgpt,
          enableRag,
          form: modelForm,
          loadedModelName: loadedModel.model,
          images: attachedImages,
          activeSchema,
          schemaName: schemaConfig.name,
          signal: ctrl.signal,
          onEnsureChatId: sessions.setActiveChatId,
          onUpdateMessages: setMessages,
          onAfterDone: sessions.loadChatSessions,
          notify,
        });
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  };

  const handleSelectStarter = (starter: StarterCardDef) => {
    if (starter.openRunner) {
      setActiveTab("model-runner");
      return;
    }
    if (starter.enableRag) setEnableRag(true);
    if (starter.prompt) void handleSend(starter.prompt);
  };

  const ragDocCount = Number(ragStats?.total_docs ?? 0);
  const ragChunkCount = Number(ragStats?.total_chunks ?? 0);
  const ragIsDense = ragStats?.embedding_status?.mode === "dense";

  return (
    <div class="u-ws-root" data-preact-root="1">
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

      <div
        class={`subpanel${activeTab === "unified-chat" ? " active" : ""}`}
        id="sub-unified-chat"
        role="tabpanel"
        aria-hidden={activeTab === "unified-chat" ? "false" : "true"}
      >
        <div class={`uw-shell${railOpen ? "" : " rail-collapsed"}`}>
          <WorkspaceSidebar
            t={t}
            railMode={sessions.railMode}
            onSwitchMode={(mode) => {
              sessions.setRailMode(mode);
              resetDpoEdit();
              if (mode === "workspace") void sessions.loadWorkspaces();
            }}
            sessionFilter={sessions.sessionFilter}
            onSessionFilterChange={sessions.setSessionFilter}
            filteredSessions={sessions.filteredSessions}
            activeChatId={sessions.activeChatId}
            onCreateNewChat={() => void sessions.createNewChat()}
            onOpenChatSession={(cid) => void sessions.openChatSession(cid)}
            onDeleteChatSession={(cid) => void sessions.deleteChatSession(cid)}
            workspaces={sessions.workspaces}
            activeWorkspaceId={sessions.activeWorkspaceId}
            onSelectWorkspace={(wid) => void sessions.selectWorkspace(wid)}
            newWsName={sessions.newWsName}
            onNewWsNameChange={sessions.setNewWsName}
            onCreateWorkspace={() => void sessions.createWorkspace()}
            wsSessions={sessions.wsSessions}
            activeWsSessionId={sessions.activeWsSessionId}
            onCreateWsSession={() => void sessions.createWsSession()}
            onLoadWsMessages={(sid) => void sessions.loadWorkspaceMessages(sid)}
            onExportWorkspaceDpo={() => void sessions.exportWorkspaceDpo()}
            onDownloadDpo={bridge.downloadFile ? () => void bridge.downloadFile?.(sessions.lastDpoPath) : undefined}
          />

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
              if (e.dataTransfer?.files?.length) void handleAttachFiles(e.dataTransfer.files);
            }}
          >
            {draggingFile && (
              <div class="uw-drop-overlay">
                <div class="uw-drop-box">{t("ws.drop_hint")}</div>
              </div>
            )}

            <WorkspaceHeader
              t={t}
              loadedModel={loadedModel}
              ragDocCount={ragDocCount}
              ragChunkCount={ragChunkCount}
              ragIsDense={ragIsDense}
              promptsOpen={promptsOpen}
              promptTemplates={promptTemplates}
              onToggleRail={() => setRailOpen((v) => !v)}
              onOpenSettings={() => setDrawerOpen(true)}
              onToggleSettings={() => setDrawerOpen((v) => !v)}
              onTogglePrompts={() => setPromptsOpen((v) => !v)}
              onClosePrompts={() => setPromptsOpen(false)}
              onApplyPromptTemplate={(p) => {
                if (p.system_prompt) updateModelForm({ systemPrompt: p.system_prompt });
                if (p.starter_message) setDraft(p.starter_message);
                setPromptsOpen(false);
                notify(`Đã nạp Prompt '${p.title}'!`, "ok");
              }}
              onClearChat={() => {
                setMessages([]);
                sessions.setActiveChatId("");
                resetDpoEdit();
              }}
            />

            <ChatTranscript
              t={t}
              messages={messages}
              editingIdx={dpoEdit.idx}
              correctionText={dpoEdit.text}
              rateButtonClass="btn-ch-rate"
              feedEndRef={feedEndRef}
              onSelectStarter={handleSelectStarter}
              onRateMessage={(idx, rating, corrected) => void handleRateMessage(idx, rating, corrected)}
              onToggleEditDpo={(idx) =>
                setDpoEdit((prev) => ({ idx: prev.idx === idx ? null : idx, text: "" }))
              }
              onCorrectionTextChange={(val) => setDpoEdit((prev) => ({ ...prev, text: val }))}
              onSaveCorrection={(idx) => {
                if (!dpoEdit.text.trim()) {
                  notify("Nhập câu trả lời chuẩn trước khi lưu DPO!", "warn");
                  return;
                }
                void handleRateMessage(idx, "down", dpoEdit.text.trim());
              }}
              onCancelEditDpo={resetDpoEdit}
              onOpenHitlQueue={() => {
                if (window.evoApp?.navigate) void window.evoApp.navigate("enterprise", "ent-ops");
              }}
            />

            <ChatComposer
              t={t}
              draft={draft}
              onDraftChange={setDraft}
              streaming={streaming}
              uploadingDoc={uploadingDoc}
              enableRag={enableRag}
              ragChunkCount={ragChunkCount}
              enableMemgpt={enableMemgpt}
              enableMcpTools={enableMcpTools}
              isEnterprise={isEnterprise}
              tenants={tenants}
              selectedTenantId={selectedTenantId}
              visionImages={visionImages}
              schemaConfig={schemaConfig}
              fileInputRef={fileInputRef}
              visionInputRef={visionInputRef}
              onAttachFiles={(files) => void handleAttachFiles(files)}
              onAttachVisionImages={(files) => void handleAttachVisionImages(files)}
              onRemoveVisionImage={(idx) => setVisionImages((prev) => prev.filter((_, j) => j !== idx))}
              onToggleSchema={() => setSchemaConfig((prev) => ({ ...prev, enabled: !prev.enabled }))}
              onSelectSchemaPreset={(name, text) => setSchemaConfig((prev) => ({ ...prev, name, text }))}
              onSchemaTextChange={(text) => setSchemaConfig((prev) => ({ ...prev, text }))}
              onToggleRag={() => setEnableRag((v) => !v)}
              onToggleMemgpt={() => setEnableMemgpt((v) => !v)}
              onToggleMcp={() => setEnableMcpTools((v) => !v)}
              onSelectTenant={(nextTid) => {
                if (nextTid !== selectedTenantId && messages.length > 0) {
                  setMessages([]);
                  sessions.setActiveChatId("");
                  notify(
                    "Đã chuyển Tenant RAG — tự động mở luồng trò chuyện mới để tránh rò rỉ ngữ cảnh liên Tenant.",
                    "info"
                  );
                }
                setSelectedTenantId(nextTid);
              }}
              onSend={() => void handleSend()}
              onStop={() => abortRef.current?.abort()}
            />
          </section>

          <ModelSettingsDrawer
            t={t}
            open={drawerOpen}
            activePreset={activePreset}
            form={modelForm}
            connecting={connecting}
            onClose={() => setDrawerOpen(false)}
            onSelectPreset={(presetKey, prompt, shouldRag) => {
              setActivePreset(presetKey);
              updateModelForm({ systemPrompt: prompt });
              if (shouldRag) setEnableRag(true);
            }}
            onUpdateForm={updateModelForm}
            onConnect={() => void handleConnectModel()}
            onOpenModelRunner={() => {
              setDrawerOpen(false);
              setActiveTab("model-runner");
            }}
          />
        </div>
      </div>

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
