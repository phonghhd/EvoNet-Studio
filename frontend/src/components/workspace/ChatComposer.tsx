import type { RefObject, VNode } from "preact";
import type { EnterpriseTenant, VisionImageAttachment } from "../../types";
import { JSON_SCHEMA_PRESETS, type SchemaConfigState } from "./WorkspaceHelpers";

export interface ChatComposerProps {
  t: (key: string) => string;
  draft: string;
  onDraftChange: (val: string) => void;
  streaming: boolean;
  uploadingDoc: boolean;
  enableRag: boolean;
  ragChunkCount: number;
  enableMemgpt: boolean;
  enableMcpTools: boolean;
  isEnterprise: boolean;
  tenants: EnterpriseTenant[];
  selectedTenantId: string;
  visionImages: VisionImageAttachment[];
  schemaConfig: SchemaConfigState;
  fileInputRef: RefObject<HTMLInputElement>;
  visionInputRef: RefObject<HTMLInputElement>;
  onAttachFiles: (files: FileList | File[]) => void;
  onAttachVisionImages: (files: FileList | File[]) => void;
  onRemoveVisionImage: (idx: number) => void;
  onToggleSchema: () => void;
  onSelectSchemaPreset: (name: string, schema: string) => void;
  onSchemaTextChange: (text: string) => void;
  onToggleRag: () => void;
  onToggleMemgpt: () => void;
  onToggleMcp: () => void;
  onSelectTenant: (tenantId: string) => void;
  onSend: () => void;
  onStop: () => void;
}

export function ChatComposer({
  t,
  draft,
  onDraftChange,
  streaming,
  uploadingDoc,
  enableRag,
  ragChunkCount,
  enableMemgpt,
  enableMcpTools,
  isEnterprise,
  tenants,
  selectedTenantId,
  visionImages,
  schemaConfig,
  fileInputRef,
  visionInputRef,
  onAttachFiles,
  onAttachVisionImages,
  onRemoveVisionImage,
  onToggleSchema,
  onSelectSchemaPreset,
  onSchemaTextChange,
  onToggleRag,
  onToggleMemgpt,
  onToggleMcp,
  onSelectTenant,
  onSend,
  onStop,
}: ChatComposerProps): VNode {
  return (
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
            if (files && files.length) onAttachFiles(files);
          }}
        />
        <button
          type="button"
          class="uw-tool-pill"
          id="btn-uw-attach"
          disabled={uploadingDoc}
          onClick={() => fileInputRef.current?.click()}
        >
          {uploadingDoc ? t("ws.uploading") : t("ws.attach_doc")}
        </button>

        <input
          ref={visionInputRef}
          type="file"
          class="u-sr-file"
          multiple
          accept="image/png,image/jpeg,image/webp,image/gif"
          onChange={(e) => {
            const files = (e.currentTarget as HTMLInputElement).files;
            if (files && files.length) onAttachVisionImages(files);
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
          class={`uw-tool-pill${schemaConfig.enabled ? " active" : ""}`}
          id="uw-toggle-schema"
          aria-pressed={schemaConfig.enabled ? "true" : "false"}
          onClick={onToggleSchema}
        >
          {t("ws.schema_toggle")}
        </button>

        <button
          type="button"
          class={`uw-tool-pill${enableRag ? " active" : ""}`}
          id="uw-toggle-rag"
          aria-pressed={enableRag ? "true" : "false"}
          onClick={onToggleRag}
        >
          {t("ws.rag_toggle")}
          {ragChunkCount > 0 && <span class="uw-pill-count">{ragChunkCount}</span>}
        </button>

        <button
          type="button"
          class={`uw-tool-pill${enableMemgpt ? " active" : ""}`}
          id="uw-toggle-memgpt"
          aria-pressed={enableMemgpt ? "true" : "false"}
          onClick={onToggleMemgpt}
        >
          {t("ws.memgpt_toggle")}
        </button>

        {isEnterprise && (
          <button
            type="button"
            class={`uw-tool-pill${enableMcpTools ? " active" : ""}`}
            id="uw-toggle-mcp"
            aria-pressed={enableMcpTools ? "true" : "false"}
            onClick={onToggleMcp}
          >
            {t("ws.mcp_toggle")}
          </button>
        )}

        {isEnterprise && tenants.length > 0 && (
          <select
            class="uw-tenant-select"
            aria-label="Tenant RAG"
            value={selectedTenantId}
            onChange={(e) => onSelectTenant((e.currentTarget as HTMLSelectElement).value)}
          >
            <option value="">{t("ws.tenant.global")}</option>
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
                aria-label={t("ws.delete")}
                onClick={() => onRemoveVisionImage(iIdx)}
              >
                ✕
              </button>
            </div>
          ))}
        </div>
      )}

      {schemaConfig.enabled && (
        <div class="uw-schema-panel" id="uw-schema-panel">
          <div class="uw-schema-head">
            <strong>
              {t("ws.schema.heading")} ({schemaConfig.name})
            </strong>
            <div class="uw-schema-presets">
              {Object.entries(JSON_SCHEMA_PRESETS).map(([pk, pval]) => (
                <button
                  key={pk}
                  type="button"
                  class="pg-chip"
                  onClick={() => onSelectSchemaPreset(pval.name, pval.schema)}
                >
                  {t(pval.labelKey)}
                </button>
              ))}
            </div>
          </div>
          <textarea
            id="uw-schema-input"
            class="uw-schema-textarea"
            rows={4}
            value={schemaConfig.text}
            onInput={(e) => onSchemaTextChange((e.currentTarget as HTMLTextAreaElement).value)}
          />
        </div>
      )}

      <div class="uw-input-row">
        <textarea
          id="uw-input"
          rows={2}
          placeholder={t("ws.composer_placeholder")}
          value={draft}
          onInput={(e) => onDraftChange((e.currentTarget as HTMLTextAreaElement).value)}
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
              onAttachVisionImages(imgs);
            }
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              onSend();
            }
          }}
        />
        {streaming ? (
          <button type="button" class="btn btn-danger uw-send-btn" id="btn-uw-stop" onClick={onStop}>
            {t("ws.stop")}
          </button>
        ) : (
          <button type="button" class="btn btn-ok uw-send-btn" id="btn-uw-send" onClick={onSend}>
            {t("ws.send")}
          </button>
        )}
      </div>
    </div>
  );
}
