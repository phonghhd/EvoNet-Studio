import type { VNode } from "preact";
import { Badge } from "../ui";
import type { LoadedModelInfo, PromptTemplate } from "../../types";

export interface WorkspaceHeaderProps {
  t: (key: string) => string;
  loadedModel: LoadedModelInfo;
  ragDocCount: number;
  ragChunkCount: number;
  ragIsDense: boolean;
  promptsOpen: boolean;
  promptTemplates: PromptTemplate[];
  onToggleRail: () => void;
  onOpenSettings: () => void;
  onToggleSettings: () => void;
  onTogglePrompts: () => void;
  onClosePrompts: () => void;
  onApplyPromptTemplate: (prompt: PromptTemplate) => void;
  onClearChat: () => void;
}

export function WorkspaceHeader({
  t,
  loadedModel,
  ragDocCount,
  ragChunkCount,
  ragIsDense,
  promptsOpen,
  promptTemplates,
  onToggleRail,
  onOpenSettings,
  onToggleSettings,
  onTogglePrompts,
  onClosePrompts,
  onApplyPromptTemplate,
  onClearChat,
}: WorkspaceHeaderProps): VNode {
  return (
    <header class="uw-header">
      <div class="uw-header-left">
        <button
          type="button"
          class="btn btn-sm btn-outline"
          title={t("ws.toggle_rail")}
          aria-label={t("ws.toggle_rail")}
          onClick={onToggleRail}
        >
          ☰
        </button>
        <button type="button" class="uw-model-pill" id="btn-uw-model-pill" onClick={onOpenSettings}>
          <span class="uw-dot-ok" aria-hidden="true" />
          <strong>{loadedModel.model || "micro-core-edge"}</strong>
          <span class="uw-pill-sub">({loadedModel.backend || "edge"})</span>
          {loadedModel.lora_path && (
            <Badge tone="accent" compact>
              🧩 LoRA
            </Badge>
          )}
        </button>
        {ragChunkCount > 0 && (
          <Badge tone={ragIsDense ? "ok" : "info"} compact>
            📚 {ragDocCount} docs • {ragChunkCount} chunks
          </Badge>
        )}
      </div>

      <div class="uw-header-right">
        <div class="uw-popover-wrap">
          <button type="button" class="btn btn-sm btn-outline" id="btn-uw-prompts" onClick={onTogglePrompts}>
            {t("ws.prompt_lib")}
          </button>
          {promptsOpen && (
            <div class="uw-popover card">
              <div class="u-card-head">
                <strong>{t("ws.prompts.heading")}</strong>
                <button type="button" class="btn btn-sm btn-outline" onClick={onClosePrompts}>
                  ✕
                </button>
              </div>
              {promptTemplates.length === 0 ? (
                <div class="subtitle">{t("ws.prompts.empty")}</div>
              ) : (
                <div class="uw-prompt-list">
                  {promptTemplates.slice(0, 8).map((p) => (
                    <button
                      key={p.id}
                      type="button"
                      class="uw-prompt-item"
                      onClick={() => onApplyPromptTemplate(p)}
                    >
                      <strong>{p.title}</strong>
                      <span class="subtitle">{p.department || t("ws.prompts.default_dept")}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <button type="button" class="btn btn-sm btn-outline" id="btn-uw-settings" onClick={onToggleSettings}>
          {t("ws.model_settings")}
        </button>
        <button type="button" class="btn btn-sm btn-outline" id="btn-uw-clear" onClick={onClearChat}>
          {t("ws.clear")}
        </button>
      </div>
    </header>
  );
}
