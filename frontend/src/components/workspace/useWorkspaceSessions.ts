import { useCallback, useMemo, useState } from "preact/hooks";
import { apiDelete, apiGet, apiPost } from "../../lib/api";
import type {
  ChatMessage,
  ChatSessionDetail,
  ChatSessionSummary,
  WorkspaceMessage,
  WorkspaceRecord,
  WorkspaceSession,
} from "../../types";

export interface UseWorkspaceSessionsOptions {
  selectedTenantId: string;
  systemPrompt: string;
  notify: (msg: string, kind?: "info" | "ok" | "warn" | "error") => void;
  downloadFile?: (relPath: string) => Promise<void> | void;
  onReplaceMessages: (msgs: ChatMessage[]) => void;
  onSyncSessionMeta: (meta: { systemPrompt?: string; tenantId?: string }) => void;
  onResetDpoEdit: () => void;
}

export function useWorkspaceSessions({
  selectedTenantId,
  systemPrompt,
  notify,
  downloadFile,
  onReplaceMessages,
  onSyncSessionMeta,
  onResetDpoEdit,
}: UseWorkspaceSessionsOptions) {
  const [railMode, setRailMode] = useState<"chat" | "workspace">("chat");
  const [sessionFilter, setSessionFilter] = useState("");
  const [chatSessions, setChatSessions] = useState<ChatSessionSummary[]>([]);
  const [activeChatId, setActiveChatId] = useState("");
  const [workspaces, setWorkspaces] = useState<WorkspaceRecord[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState("mac_dinh");
  const [wsSessions, setWsSessions] = useState<WorkspaceSession[]>([]);
  const [activeWsSessionId, setActiveWsSessionId] = useState("");
  const [newWsName, setNewWsName] = useState("");
  const [lastDpoPath, setLastDpoPath] = useState("outputs/workspace_dpo_dataset.jsonl");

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

  const openChatSession = useCallback(
    async (cid: string) => {
      try {
        const res = await apiGet<{ session?: ChatSessionDetail }>(`/api/chat/sessions/${encodeURIComponent(cid)}`);
        const sess = res.session;
        if (!sess) return;
        setRailMode("chat");
        setActiveChatId(cid);
        onReplaceMessages(sess.messages || []);
        onSyncSessionMeta({
          systemPrompt: sess.system_prompt,
          tenantId: sess.tenant_id !== undefined ? sess.tenant_id || "" : undefined,
        });
        onResetDpoEdit();
      } catch (err) {
        notify(err instanceof Error ? err.message : String(err), "error");
      }
    },
    [notify, onReplaceMessages, onResetDpoEdit, onSyncSessionMeta]
  );

  const createNewChat = useCallback(async () => {
    try {
      const res = await apiPost<{ session?: { chat_id?: string } }>("/api/chat/sessions", {
        title: "Cuộc trò chuyện mới",
        system_prompt: systemPrompt.trim(),
        tenant_id: selectedTenantId,
      });
      setRailMode("chat");
      setActiveChatId(res.session?.chat_id || "");
      onReplaceMessages([]);
      onResetDpoEdit();
      await loadChatSessions();
      notify("Đã tạo cuộc trò chuyện mới!", "ok");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  }, [loadChatSessions, notify, onReplaceMessages, onResetDpoEdit, selectedTenantId, systemPrompt]);

  const deleteChatSession = useCallback(
    async (cid: string) => {
      try {
        await apiDelete(`/api/chat/sessions/${encodeURIComponent(cid)}`);
        if (activeChatId === cid) {
          setActiveChatId("");
          onReplaceMessages([]);
        }
        await loadChatSessions();
      } catch (err) {
        notify(err instanceof Error ? err.message : String(err), "error");
      }
    },
    [activeChatId, loadChatSessions, notify, onReplaceMessages]
  );

  const loadWorkspaceMessages = useCallback(
    async (sid: string) => {
      setActiveWsSessionId(sid);
      if (!sid) {
        onReplaceMessages([]);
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
        onReplaceMessages(mapped);
        onResetDpoEdit();
      } catch (err) {
        notify(err instanceof Error ? err.message : String(err), "error");
      }
    },
    [notify, onReplaceMessages, onResetDpoEdit]
  );

  const selectWorkspace = useCallback(
    async (wid: string) => {
      setActiveWorkspaceId(wid);
      try {
        const sRes = await apiGet<{ sessions?: WorkspaceSession[] }>(
          `/api/workspaces/sessions?workspace_id=${encodeURIComponent(wid)}`
        );
        const list = sRes.sessions || [];
        setWsSessions(list);
        await loadWorkspaceMessages(list[0]?.ma_phien || list[0]?.id || "");
      } catch (err) {
        notify(err instanceof Error ? err.message : String(err), "error");
      }
    },
    [loadWorkspaceMessages, notify]
  );

  const createWorkspace = useCallback(async () => {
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
  }, [loadWorkspaces, newWsName, notify]);

  const createWsSession = useCallback(async () => {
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
  }, [activeWorkspaceId, loadWorkspaceMessages, notify, selectWorkspace]);

  const exportWorkspaceDpo = useCallback(async () => {
    try {
      const res = await apiPost<{ duong_dan?: string }>("/api/workspaces/export-dpo", {
        workspace_id: activeWorkspaceId || null,
      });
      if (res.duong_dan) setLastDpoPath(res.duong_dan);
      notify("Đã xuất DPO dataset từ Workspace!", "ok");
      if (downloadFile && res.duong_dan) void downloadFile(res.duong_dan);
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  }, [activeWorkspaceId, downloadFile, notify]);

  const filteredSessions = useMemo(() => {
    const q = sessionFilter.trim().toLowerCase();
    return q ? chatSessions.filter((s) => s.title.toLowerCase().includes(q)) : chatSessions;
  }, [chatSessions, sessionFilter]);

  return {
    railMode,
    setRailMode,
    sessionFilter,
    setSessionFilter,
    filteredSessions,
    activeChatId,
    setActiveChatId,
    workspaces,
    activeWorkspaceId,
    wsSessions,
    activeWsSessionId,
    setActiveWsSessionId,
    newWsName,
    setNewWsName,
    lastDpoPath,
    loadChatSessions,
    loadWorkspaces,
    openChatSession,
    createNewChat,
    deleteChatSession,
    loadWorkspaceMessages,
    selectWorkspace,
    createWorkspace,
    createWsSession,
    exportWorkspaceDpo,
  };
}
