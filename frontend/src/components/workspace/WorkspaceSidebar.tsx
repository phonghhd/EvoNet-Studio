import type { VNode } from "preact";
import type { ChatSessionSummary, WorkspaceRecord, WorkspaceSession } from "../../types";

export interface WorkspaceSidebarProps {
  t: (key: string) => string;
  railMode: "chat" | "workspace";
  onSwitchMode: (mode: "chat" | "workspace") => void;
  sessionFilter: string;
  onSessionFilterChange: (val: string) => void;
  filteredSessions: ChatSessionSummary[];
  activeChatId: string;
  onCreateNewChat: () => void;
  onOpenChatSession: (chatId: string) => void;
  onDeleteChatSession: (chatId: string) => void;
  workspaces: WorkspaceRecord[];
  activeWorkspaceId: string;
  onSelectWorkspace: (workspaceId: string) => void;
  newWsName: string;
  onNewWsNameChange: (val: string) => void;
  onCreateWorkspace: () => void;
  wsSessions: WorkspaceSession[];
  activeWsSessionId: string;
  onCreateWsSession: () => void;
  onLoadWsMessages: (sessionId: string) => void;
  onExportWorkspaceDpo: () => void;
  onDownloadDpo?: () => void;
}

export function WorkspaceSidebar({
  t,
  railMode,
  onSwitchMode,
  sessionFilter,
  onSessionFilterChange,
  filteredSessions,
  activeChatId,
  onCreateNewChat,
  onOpenChatSession,
  onDeleteChatSession,
  workspaces,
  activeWorkspaceId,
  onSelectWorkspace,
  newWsName,
  onNewWsNameChange,
  onCreateWorkspace,
  wsSessions,
  activeWsSessionId,
  onCreateWsSession,
  onLoadWsMessages,
  onExportWorkspaceDpo,
  onDownloadDpo,
}: WorkspaceSidebarProps): VNode {
  return (
    <aside class="uw-rail card" aria-label="Chat history and workspaces">
      <div class="uw-rail-mode" role="group">
        <button
          type="button"
          class={`uw-mode-pill${railMode === "chat" ? " active" : ""}`}
          id="btn-uw-mode-chat"
          onClick={() => onSwitchMode("chat")}
        >
          {t("ws.mode.chat")}
        </button>
        <button
          type="button"
          class={`uw-mode-pill${railMode === "workspace" ? " active" : ""}`}
          id="btn-uw-mode-ws"
          onClick={() => onSwitchMode("workspace")}
        >
          {t("ws.mode.dpo")}
        </button>
      </div>

      {railMode === "chat" ? (
        <>
          <button type="button" class="btn btn-ok btn-sm uw-full-btn" id="btn-uw-new-chat" onClick={onCreateNewChat}>
            {t("ws.new_chat")}
          </button>
          <input
            type="search"
            class="uw-rail-search"
            placeholder={t("ws.search_sessions")}
            value={sessionFilter}
            onInput={(e) => onSessionFilterChange((e.currentTarget as HTMLInputElement).value)}
          />
          <div class="uw-sess-list">
            {filteredSessions.length === 0 ? (
              <div class="subtitle uw-empty-rail">{t("ws.empty_sessions")}</div>
            ) : (
              filteredSessions.map((s) => (
                <div
                  key={s.chat_id}
                  class={`chat-sess-item${s.chat_id === activeChatId ? " active" : ""}`}
                  onClick={() => onOpenChatSession(s.chat_id)}
                >
                  <div class="chat-sess-title" title={s.title}>
                    {s.title}
                  </div>
                  <div class="uw-sess-meta">
                    <span class="subtitle">{s.message_count ?? 0}</span>
                    <button
                      type="button"
                      class="btn-del-chat-sess"
                      title={t("ws.delete")}
                      aria-label={t("ws.delete")}
                      onClick={(ev) => {
                        ev.stopPropagation();
                        onDeleteChatSession(s.chat_id);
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
              onInput={(e) => onNewWsNameChange((e.currentTarget as HTMLInputElement).value)}
            />
            <button type="button" class="btn btn-ok btn-sm" onClick={onCreateWorkspace}>
              ➕
            </button>
          </div>

          <label for="uw-ws-select">Workspace (SQLite)</label>
          <select
            id="uw-ws-select"
            value={activeWorkspaceId}
            onChange={(e) => onSelectWorkspace((e.currentTarget as HTMLSelectElement).value)}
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
            <button type="button" class="btn btn-ok btn-sm" onClick={onCreateWsSession}>
              {t("ws.new_session")}
            </button>
            <button type="button" class="btn btn-outline btn-sm" onClick={onExportWorkspaceDpo}>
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
                    onClick={() => onLoadWsMessages(sid)}
                  >
                    <div class="chat-sess-title">{s.tieu_de || s.title || sid}</div>
                  </div>
                );
              })
            )}
          </div>

          {onDownloadDpo && (
            <button type="button" class="btn btn-outline btn-sm uw-full-btn" onClick={onDownloadDpo}>
              {t("ws.download_dpo")}
            </button>
          )}
        </div>
      )}
    </aside>
  );
}
