export type LangCode = "vi" | "en" | "fr" | "de" | "ru" | "zh" | "ja" | "ko";

export interface CitationItem {
  index?: number;
  doc_id?: string;
  page?: number | string | null;
  section_path?: string;
  has_table?: boolean;
  score?: number | null;
  snippet?: string;
  text?: string;
}

export interface ChatConfig {
  backend?: string;
  model_path?: string;
  base_url?: string;
  system_prompt?: string;
  temperature?: number;
  max_tokens?: number;
  has_api_key?: boolean;
}

export interface LoadedModelInfo {
  backend?: string;
  model?: string;
  lora_path?: string;
}

export interface ChatSessionSummary {
  chat_id: string;
  title: string;
  message_count?: number;
  updated_at?: string;
  tenant_id?: string;
}

export interface VisionImageAttachment {
  name: string;
  mime_type: string;
  data_url: string;
  size_bytes?: number;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  citations?: CitationItem[];
  model?: string;
  rating?: "up" | "down" | "";
  trace_id?: string;
  dlp_action?: string;
  speed_label?: string;
  tool_calls?: Array<{ tool: string; name?: string; arguments?: Record<string, unknown>; result?: unknown; status?: string; approval_id?: string }>;
  pending_approvals?: string[];
  images?: VisionImageAttachment[];
  structured_valid?: boolean | null;
  schema_errors?: string[];
  workspace_msg_id?: number;
}

export interface ChatSessionDetail {
  chat_id: string;
  title: string;
  system_prompt?: string;
  tenant_id?: string;
  messages: ChatMessage[];
}

export interface WorkspaceRecord {
  ma_workspace?: string;
  id?: string;
  ten?: string;
  name?: string;
  mo_ta?: string;
  chu_so_huu?: string;
}

export interface WorkspaceSession {
  ma_phien?: string;
  id?: string;
  tieu_de?: string;
  title?: string;
  ma_workspace?: string;
}

export interface WorkspaceMessage {
  id?: number;
  id_tin_nhan?: number;
  vai_tro?: string;
  role?: string;
  noi_dung?: string;
  content?: string;
  danh_gia?: string;
  rating?: string;
}

export interface RagEmbeddingStatus {
  mode: string;
  provider?: string;
  backend?: string;
  model_id?: string;
  dim?: number;
  fts5_enabled?: boolean;
  fts5_chunk_count?: number;
  reindex_required?: boolean;
  warning?: string;
}

export interface RagStats {
  total_chunks?: number;
  total_docs?: number;
  embedding_status?: RagEmbeddingStatus;
  [key: string]: unknown;
}

export interface RagDocument {
  doc_id: string;
  format?: string;
  chunks: number;
  size_bytes?: number;
  ocr_used?: boolean;
}

export interface RagChunk {
  index: number;
  text: string;
  char_count: number;
  page?: number | string | null;
  has_table?: boolean;
  section_path?: string;
}

export interface RagQueryResult {
  answer?: string;
  ragas?: Record<string, number | undefined>;
  citation_verification?: {
    citation_status?: string;
    grounded_ratio?: number;
  };
  graph_context?: unknown[];
  lexical_engine?: string;
  embedding_status?: RagEmbeddingStatus;
  citations?: CitationItem[];
  sources?: Array<{
    ma?: string;
    diem?: number;
    noi_dung?: string;
    text?: string;
    metadata?: { ma_tai_lieu?: string; filename?: string; noi_dung?: string; page?: number };
  }>;
}

export interface RagGraphPayload {
  nodes?: Array<{ id: string; label?: string }>;
  edges?: Array<{ source: string; target: string; relation?: string }>;
  [key: string]: unknown;
}

export interface PromptTemplate {
  id: string;
  title: string;
  department?: string;
  system_prompt?: string;
  starter_message?: string;
  tags?: string[];
}

export interface EnterpriseTenant {
  tenant_id: string;
  name?: string;
  department?: string;
}

export interface StudioBridge {
  toast?: (msg: string, kind?: "info" | "ok" | "warn" | "error") => void;
  uiConfirm?: (msg: string, opts?: { danger?: boolean; title?: string }) => Promise<boolean>;
  uiPrompt?: (msg: string, defaultValue?: string) => Promise<string | null>;
  downloadFile?: (relPath: string) => Promise<void> | void;
  drawKnowledgeGraph?: (canvas: HTMLCanvasElement, graph: RagGraphPayload) => void;
  renderModelRunnerLab?: (container: HTMLElement) => Promise<void> | void;
  navigate?: (viewKey: string, subtab?: string | null) => Promise<void> | void;
  initialEnableRag?: boolean;
  initialPrompt?: { title?: string; system_prompt?: string; starter_message?: string } | null;
}

declare global {
  interface Window {
    evoEdition?: string;
    evoRole?: string;
    evoUser?: string;
    evoApp?: {
      navigate: (viewKey: string, subtab?: string | null, afterRender?: ((el: HTMLElement | null) => void) | null) => Promise<void>;
      requireLogin: () => void;
      syncSession: () => Promise<boolean>;
      openAccountModal: (tab?: string) => Promise<void>;
      getEntToken?: () => string;
    };
    evoI18n?: {
      LANGUAGES?: ReadonlyArray<{ code: string; short: string; flag: string; name: string }>;
      DICT?: Record<string, Partial<Record<LangCode, string>>>;
      getLang?: () => string;
      setLang?: (code: string) => string;
      t?: (key: string, fallback?: string) => string;
    };
    evoUI?: {
      mountUnifiedWorkspace: (container: HTMLElement, bridge?: StudioBridge) => void;
      mountRagStudio: (container: HTMLElement, bridge?: StudioBridge) => void;
      unmountActiveView: () => void;
      setPendingWorkspaceIntent: (intent: { enableRag?: boolean; prompt?: PromptTemplate | null }) => void;
      version: string;
    };
  }
}
