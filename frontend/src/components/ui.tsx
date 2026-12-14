import type { ComponentChildren, VNode } from "preact";
import { copyToClipboard } from "../lib/api";
import type { CitationItem } from "../types";

export type BadgeTone = "ok" | "warn" | "danger" | "info" | "accent";

export function Badge({
  tone = "info",
  compact = false,
  children,
}: {
  tone?: BadgeTone;
  compact?: boolean;
  children: ComponentChildren;
}): VNode {
  const cls = `chip chip-${tone === "accent" ? "info u-chip-accent" : tone}${compact ? " chip-compact" : ""}`;
  return <span class={cls}>{children}</span>;
}

export function MetricCard({
  label,
  value,
  maxVal = 1.0,
  suffix = "",
}: {
  label: string;
  value: number | undefined | null;
  maxVal?: number;
  suffix?: string;
}): VNode {
  const num = Number(value);
  const valid = Number.isFinite(num);
  const pct = valid ? Math.max(0, Math.min(100, (num / maxVal) * 100)) : 0;
  const tone = pct >= 75 ? "ok" : pct >= 50 ? "warn" : "danger";
  const disp = valid
    ? maxVal === 1.0
      ? `${(num * 100).toFixed(1)}%`
      : `${num.toFixed(2)}${suffix}`
    : "N/A";
  const bucket = Math.round(pct / 5) * 5;

  return (
    <div class="metric-card">
      <div class="metric-label">{label}</div>
      <div class="metric-val">{disp}</div>
      <div class="bar-track">
        <div class={`bar-fill ${tone} u-pct-${bucket}`} />
      </div>
    </div>
  );
}

export function EmptyState({
  icon = "✨",
  title,
  subtitle,
  action,
}: {
  icon?: string;
  title: string;
  subtitle?: string;
  action?: ComponentChildren;
}): VNode {
  return (
    <div class="u-empty-state">
      <div class="u-empty-icon" aria-hidden="true">
        {icon}
      </div>
      <div class="u-empty-title">{title}</div>
      {subtitle && <p class="u-empty-sub">{subtitle}</p>}
      {action && <div class="u-empty-actions">{action}</div>}
    </div>
  );
}

// Pure Preact VNode inline markdown renderer (zero raw innerHTML injection -> 100% XSS safe)
function renderInlineTokens(text: string): ComponentChildren[] {
  const nodes: ComponentChildren[] = [];
  const tokenRe = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*\n]+\*|\[\d{1,2}\])/g;
  let lastIdx = 0;
  let match: RegExpExecArray | null;
  let k = 0;
  while ((match = tokenRe.exec(text)) !== null) {
    if (match.index > lastIdx) {
      nodes.push(text.slice(lastIdx, match.index));
    }
    const tok = match[0];
    if (tok.startsWith("`") && tok.endsWith("`")) {
      nodes.push(
        <code key={k++} class="md-inline-code">
          {tok.slice(1, -1)}
        </code>
      );
    } else if (tok.startsWith("**") && tok.endsWith("**")) {
      nodes.push(<strong key={k++}>{tok.slice(2, -2)}</strong>);
    } else if (tok.startsWith("*") && tok.endsWith("*")) {
      nodes.push(<em key={k++}>{tok.slice(1, -1)}</em>);
    } else if (tok.startsWith("[") && tok.endsWith("]")) {
      nodes.push(
        <span key={k++} class="cite-inline">
          {tok}
        </span>
      );
    } else {
      nodes.push(tok);
    }
    lastIdx = match.index + tok.length;
  }
  if (lastIdx < text.length) {
    nodes.push(text.slice(lastIdx));
  }
  return nodes;
}

function renderMarkdownBlocks(rawText: string): VNode[] {
  const lines = rawText.replace(/\r\n/g, "\n").split("\n");
  const blocks: VNode[] = [];
  let i = 0;
  let key = 0;

  while (i < lines.length) {
    const raw = lines[i];
    const trimmed = raw.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Fenced code block
    if (trimmed.startsWith("```")) {
      const lang = trimmed.slice(3).trim() || "text";
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1;
      const codeStr = codeLines.join("\n");
      blocks.push(
        <div key={key++} class="md-code-wrap">
          <div class="md-code-head">
            <span class="md-code-lang">{lang}</span>
            <button
              type="button"
              class="btn-md-copy"
              onClick={() => {
                void copyToClipboard(codeStr, "Code");
              }}
            >
              📋 Copy
            </button>
          </div>
          <pre class="md-pre">
            <code>{codeStr}</code>
          </pre>
        </div>
      );
      continue;
    }

    // Markdown table
    if (
      trimmed.startsWith("|") &&
      trimmed.endsWith("|") &&
      i + 1 < lines.length &&
      /^\|[\s:|-]+\|$/.test(lines[i + 1].trim())
    ) {
      const headers = trimmed
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|") && lines[i].trim().endsWith("|")) {
        rows.push(
          lines[i]
            .trim()
            .slice(1, -1)
            .split("|")
            .map((c) => c.trim())
        );
        i += 1;
      }
      blocks.push(
        <div key={key++} class="md-table-wrap">
          <table>
            <thead>
              <tr>
                {headers.map((h, idx) => (
                  <th key={idx}>{renderInlineTokens(h)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, rIdx) => (
                <tr key={rIdx}>
                  {r.map((cell, cIdx) => (
                    <td key={cIdx}>{renderInlineTokens(cell)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // Heading
    const hMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (hMatch) {
      const lvl = hMatch[1].length;
      const body = renderInlineTokens(hMatch[2]);
      if (lvl === 1) blocks.push(<h2 key={key++} class="md-h">{body}</h2>);
      else if (lvl === 2) blocks.push(<h3 key={key++} class="md-h">{body}</h3>);
      else if (lvl === 3) blocks.push(<h4 key={key++} class="md-h">{body}</h4>);
      else blocks.push(<h5 key={key++} class="md-h">{body}</h5>);
      i += 1;
      continue;
    }

    // Blockquote
    if (trimmed.startsWith("> ")) {
      blocks.push(
        <blockquote key={key++} class="md-quote">
          {renderInlineTokens(trimmed.slice(2))}
        </blockquote>
      );
      i += 1;
      continue;
    }

    // Unordered list
    if (/^[-*•]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*•]\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ul key={key++} class="md-list">
          {items.map((it, idx) => (
            <li key={idx}>{renderInlineTokens(it)}</li>
          ))}
        </ul>
      );
      continue;
    }

    // Ordered list
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ol key={key++} class="md-list">
          {items.map((it, idx) => (
            <li key={idx}>{renderInlineTokens(it)}</li>
          ))}
        </ol>
      );
      continue;
    }

    // Paragraph
    blocks.push(
      <p key={key++} class="md-p">
        {renderInlineTokens(raw)}
      </p>
    );
    i += 1;
  }

  return blocks;
}

export function MarkdownView({
  text,
  thinkingLabel = "🧠 Quá trình suy luận (<think>)",
}: {
  text: string;
  thinkingLabel?: string;
}): VNode {
  const raw = String(text || "");
  const thinkMatch = raw.match(/<think>([\s\S]*?)(?:<\/think>|$)/i);
  if (!thinkMatch) {
    return (
      <div class="md-body" data-no-i18n="1">
        {renderMarkdownBlocks(raw)}
      </div>
    );
  }
  const thought = thinkMatch[1].trim();
  const rest = raw.replace(thinkMatch[0], "").trim();
  return (
    <div class="md-body" data-no-i18n="1">
      <details class="pg-think-box" open>
        <summary>{thinkingLabel}</summary>
        <div class="pg-think-body">{renderMarkdownBlocks(thought)}</div>
      </details>
      {rest && renderMarkdownBlocks(rest)}
    </div>
  );
}

export function CitationAccordion({
  citations,
  headerLabel = "📚 Nguồn trích dẫn",
}: {
  citations?: CitationItem[];
  headerLabel?: string;
}): VNode | null {
  if (!Array.isArray(citations) || citations.length === 0) return null;
  return (
    <div class="citations-wrap" data-no-i18n="1">
      <div class="citations-title">
        {headerLabel} ({citations.length})
      </div>
      {citations.map((c, idx) => {
        const num = c.index ?? idx + 1;
        const doc = c.doc_id || "document";
        const metaParts: string[] = [];
        if (c.page) metaParts.push(`Trang ${c.page}`);
        if (c.has_table) metaParts.push("📊 Bảng");
        if (c.section_path) metaParts.push(c.section_path);
        if (c.score != null && Number.isFinite(Number(c.score))) {
          metaParts.push(`score ${Number(c.score).toFixed(3)}`);
        }
        return (
          <details key={idx} class="citation-card">
            <summary>
              <span class="cite-badge">[{num}]</span>
              <strong>{doc}</strong>
              {metaParts.length > 0 && <span class="u-cite-meta">{metaParts.join(" • ")}</span>}
            </summary>
            <div class="citation-body">{c.text || c.snippet || ""}</div>
          </details>
        );
      })}
    </div>
  );
}
