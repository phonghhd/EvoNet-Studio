import type { RefObject, VNode } from "preact";
import { copyToClipboard } from "../../lib/api";
import type { ChatMessage } from "../../types";
import { Badge, CitationAccordion, MarkdownView } from "../ui";
import { WORKSPACE_STARTERS, type StarterCardDef } from "./WorkspaceHelpers";

export interface ChatTranscriptProps {
  t: (key: string) => string;
  messages: ChatMessage[];
  editingIdx: number | null;
  correctionText: string;
  rateButtonClass?: string;
  feedEndRef: RefObject<HTMLDivElement>;
  onSelectStarter: (starter: StarterCardDef) => void;
  onRateMessage: (idx: number, rating: "up" | "down", corrected?: string) => void;
  onToggleEditDpo: (idx: number) => void;
  onCorrectionTextChange: (val: string) => void;
  onSaveCorrection: (idx: number) => void;
  onCancelEditDpo: () => void;
  onOpenHitlQueue: () => void;
}

export function ChatTranscript({
  t,
  messages,
  editingIdx,
  correctionText,
  rateButtonClass = "btn-ch-rate",
  feedEndRef,
  onSelectStarter,
  onRateMessage,
  onToggleEditDpo,
  onCorrectionTextChange,
  onSaveCorrection,
  onCancelEditDpo,
  onOpenHitlQueue,
}: ChatTranscriptProps): VNode {
  return (
    <div class="chat-box uw-feed" id="uw-chat-box" data-no-i18n="1">
      {messages.length === 0 ? (
        <div class="uw-welcome">
          <div class="uw-welcome-badge">✨ EvoNet-Studio v3.0</div>
          <h3>{t("ws.welcome_title")}</h3>
          <p class="subtitle">{t("ws.welcome_sub")}</p>
          <div class="uw-starters">
            {WORKSPACE_STARTERS.map((starter) => (
              <button
                key={starter.id}
                type="button"
                class="uw-starter-card"
                onClick={() => onSelectStarter(starter)}
              >
                <strong>{t(starter.titleKey)}</strong>
                <span>{t(starter.subKey)}</span>
              </button>
            ))}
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
                <div class="subtitle">{t("ws.thinking_status")}</div>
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
                  <span>
                    {t("ws.hitl.waiting")} {m.pending_approvals.join(", ")}
                  </span>
                  <button type="button" class="btn btn-sm btn-ok" onClick={onOpenHitlQueue}>
                    {t("ws.hitl.open_queue")}
                  </button>
                </div>
              )}

              <CitationAccordion citations={m.citations} headerLabel={t("rag.citations_header")} />

              <div class="msg-actions uw-msg-actions">
                <button
                  type="button"
                  class="btn btn-sm btn-outline"
                  onClick={() => void copyToClipboard(m.content, "AI")}
                >
                  {t("ws.copy")}
                </button>
                <button
                  type="button"
                  class={`btn btn-sm btn-outline ${rateButtonClass}${m.rating === "up" ? " is-rated-ok" : ""}`}
                  onClick={() => onRateMessage(idx, "up")}
                >
                  {t("ws.rate_up")}
                </button>
                <button
                  type="button"
                  class={`btn btn-sm btn-outline ${rateButtonClass}${m.rating === "down" ? " is-rated-bad" : ""}`}
                  onClick={() => onToggleEditDpo(idx)}
                >
                  {t("ws.rate_down")}
                </button>
                {m.structured_valid === true && (
                  <Badge tone="ok" compact>
                    {t("ws.schema.valid")}
                  </Badge>
                )}
                {m.structured_valid === false && (
                  <Badge tone="warn" compact>
                    ⚠️ Schema ({(m.schema_errors || []).length} {t("ws.schema.errors")})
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
                    placeholder={t("ws.dpo.placeholder")}
                    value={correctionText}
                    onInput={(e) => onCorrectionTextChange((e.currentTarget as HTMLTextAreaElement).value)}
                  />
                  <div class="btn-row">
                    <button type="button" class="btn btn-sm btn-ok" onClick={() => onSaveCorrection(idx)}>
                      {t("ws.save_dpo")}
                    </button>
                    <button type="button" class="btn btn-sm btn-outline" onClick={onCancelEditDpo}>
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
  );
}
