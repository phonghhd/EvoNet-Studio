import type { VNode } from "preact";
import { useEffect, useRef } from "preact/hooks";
import { ROLE_PRESETS, type ModelSettingsForm } from "./WorkspaceHelpers";

export interface ModelSettingsDrawerProps {
  t: (key: string) => string;
  open: boolean;
  activePreset: string;
  form: ModelSettingsForm;
  connecting: boolean;
  onClose: () => void;
  onSelectPreset: (presetKey: string, prompt: string, enableRag?: boolean) => void;
  onUpdateForm: (patch: Partial<ModelSettingsForm>) => void;
  onConnect: () => void;
  onOpenModelRunner: () => void;
}

export function ModelSettingsDrawer({
  t,
  open,
  activePreset,
  form,
  connecting,
  onClose,
  onSelectPreset,
  onUpdateForm,
  onConnect,
  onOpenModelRunner,
}: ModelSettingsDrawerProps): VNode | null {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const prevFocus = document.activeElement as HTMLElement | null;
    closeBtnRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      if (prevFocus && typeof prevFocus.focus === "function" && prevFocus.isConnected) {
        try {
          prevFocus.focus();
        } catch {
          // ignore focus restore failure
        }
      }
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div class="uw-drawer-backdrop" onClick={onClose}>
      <aside
        class="uw-drawer card"
        role="dialog"
        aria-modal="true"
        aria-label={t("ws.drawer_title")}
        onClick={(e) => e.stopPropagation()}
      >
        <div class="u-card-head">
          <h3>{t("ws.drawer_title")}</h3>
          <button ref={closeBtnRef} type="button" class="btn btn-sm btn-outline" onClick={onClose}>
            ✕
          </button>
        </div>

        <div class="pg-filter-chips u-mb-md">
          {Object.entries(ROLE_PRESETS).map(([k, preset]) => (
            <button
              key={k}
              type="button"
              class={`pg-chip${activePreset === k ? " active" : ""}`}
              onClick={() => onSelectPreset(k, preset.prompt, preset.enableRag)}
            >
              {t(preset.labelKey)}
            </button>
          ))}
        </div>

        <div class="field">
          <label for="uw-backend">{t("ws.drawer.backend")}</label>
          <select
            id="uw-backend"
            value={form.backend}
            onChange={(e) => onUpdateForm({ backend: (e.currentTarget as HTMLSelectElement).value })}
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
          <label for="uw-model">{t("ws.drawer.model_path")}</label>
          <input
            type="text"
            id="uw-model"
            value={form.modelPath}
            onInput={(e) => onUpdateForm({ modelPath: (e.currentTarget as HTMLInputElement).value })}
          />
        </div>

        <div class="form-row">
          <div>
            <label for="uw-baseurl">{t("ws.drawer.base_url")}</label>
            <input
              type="text"
              id="uw-baseurl"
              placeholder="http://127.0.0.1:11434"
              value={form.baseUrl}
              onInput={(e) => onUpdateForm({ baseUrl: (e.currentTarget as HTMLInputElement).value })}
            />
          </div>
          <div>
            <label for="uw-apikey">{t("ws.drawer.api_key")}</label>
            <input
              type="password"
              id="uw-apikey"
              placeholder={t("ws.drawer.api_key_placeholder")}
              value={form.apiKey}
              onInput={(e) => onUpdateForm({ apiKey: (e.currentTarget as HTMLInputElement).value })}
            />
          </div>
        </div>

        <div class="field">
          <label for="uw-sysprompt">{t("ws.drawer.system_prompt")}</label>
          <textarea
            id="uw-sysprompt"
            rows={3}
            value={form.systemPrompt}
            onInput={(e) => onUpdateForm({ systemPrompt: (e.currentTarget as HTMLTextAreaElement).value })}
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
              value={form.temperature}
              onInput={(e) => onUpdateForm({ temperature: (e.currentTarget as HTMLInputElement).value })}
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
              value={form.topP}
              onInput={(e) => onUpdateForm({ topP: (e.currentTarget as HTMLInputElement).value })}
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
              value={form.maxTokens}
              onInput={(e) => onUpdateForm({ maxTokens: (e.currentTarget as HTMLInputElement).value })}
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
              value={form.repPenalty}
              onInput={(e) => onUpdateForm({ repPenalty: (e.currentTarget as HTMLInputElement).value })}
            />
          </div>
        </div>

        <div class="btn-row">
          <button
            type="button"
            class="btn btn-ok"
            id="btn-uw-connect"
            disabled={connecting}
            onClick={onConnect}
          >
            {connecting ? "⏳..." : t("ws.connect_save")}
          </button>
          <button type="button" class="btn btn-outline" onClick={onOpenModelRunner}>
            {t("ws.drawer.hf_lab")}
          </button>
        </div>
      </aside>
    </div>
  );
}
