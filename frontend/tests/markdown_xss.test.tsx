import assert from "node:assert/strict";
import { describe, it } from "node:test";
import type { ComponentChildren, VNode } from "preact";
import { CitationAccordion, MarkdownView } from "../src/components/ui";

interface VNodeInspection {
  tags: string[];
  texts: string[];
  unsafeFindings: string[];
}

function inspectVNodeTree(node: ComponentChildren, acc: VNodeInspection = { tags: [], texts: [], unsafeFindings: [] }): VNodeInspection {
  if (node == null || typeof node === "boolean") return acc;
  if (typeof node === "string" || typeof node === "number") {
    acc.texts.push(String(node));
    return acc;
  }
  if (Array.isArray(node)) {
    for (const item of node) inspectVNodeTree(item, acc);
    return acc;
  }
  const vnode = node as VNode<Record<string, unknown>>;
  if (typeof vnode.type === "string") {
    const tag = vnode.type.toLowerCase();
    acc.tags.push(tag);
    if (["script", "iframe", "img", "object", "embed", "svg"].includes(tag)) {
      acc.unsafeFindings.push(`Forbidden HTML tag rendered: <${tag}>`);
    }
    const props = vnode.props || {};
    for (const [k, v] of Object.entries(props)) {
      if (k === "dangerouslySetInnerHTML") {
        acc.unsafeFindings.push("dangerouslySetInnerHTML prop found");
      }
      if (/^on[a-z]+/i.test(k) && k !== "onClick") {
        acc.unsafeFindings.push(`Unexpected event handler prop: ${k}`);
      }
      if ((k === "href" || k === "src") && typeof v === "string") {
        const low = v.trim().toLowerCase();
        if (low.startsWith("javascript:") || low.startsWith("data:text/html") || low.startsWith("vbscript:")) {
          acc.unsafeFindings.push(`Executable URI in ${k}: ${v}`);
        }
      }
    }
    inspectVNodeTree(props.children as ComponentChildren, acc);
  } else if (typeof vnode.type === "function") {
    const rendered = (vnode.type as (p: Record<string, unknown>) => ComponentChildren)(vnode.props || {});
    inspectVNodeTree(rendered, acc);
  }
  return acc;
}

describe("MarkdownView & ui.tsx XSS safety", () => {
  it("never produces executable links or raw HTML for XSS attack vectors", () => {
    const payload = [
      "# Heading with <script>alert(1)</script>",
      "",
      "<script>alert('xss')</script>",
      "<img src=x onerror=alert(1)>",
      "[Click evil](javascript:alert(1))",
      "[Data HTML](data:text/html,<script>alert(1)</script>)",
      "",
      "| Col A | Col B |",
      "|---|---|",
      "| <img src=x onerror=alert(2)> | javascript:alert(3) |",
      "",
      "```html",
      "<script>alert('fenced')</script>",
      "```",
    ].join("\n");

    const tree = MarkdownView({ text: payload });
    const result = inspectVNodeTree(tree);

    assert.deepEqual(result.unsafeFindings, []);
    assert.ok(!result.tags.includes("script"));
    assert.ok(!result.tags.includes("img"));
    assert.ok(!result.tags.includes("a"));
    // Literal text is preserved safely as text nodes (auto-escaped by Preact)
    const combinedText = result.texts.join("\n");
    assert.ok(combinedText.includes("<script>alert('xss')</script>"));
    assert.ok(combinedText.includes("<img src=x onerror=alert(1)>"));
    assert.ok(combinedText.includes("javascript:alert(1)"));
    assert.ok(combinedText.includes("data:text/html,<script>alert(1)</script>"));
  });

  it("renders <think> reasoning traces and citations safely without XSS", () => {
    const tree = MarkdownView({
      text: "<think>Checking <img src=x onerror=alert(1)></think>\n**Final answer** with citation [1].",
      thinkingLabel: "Reasoning",
    });
    const result = inspectVNodeTree(tree);
    assert.deepEqual(result.unsafeFindings, []);
    assert.ok(result.tags.includes("details"));
    assert.ok(result.tags.includes("strong"));
    assert.ok(result.texts.includes("Reasoning"));
    assert.ok(result.texts.includes("[1]"));

    const citeTree = CitationAccordion({
      citations: [
        {
          index: 1,
          doc_id: "<script>evil</script>",
          text: "javascript:alert(1) <img onerror=alert(1)>",
          score: 0.912,
        },
      ],
    });
    const citeRes = inspectVNodeTree(citeTree);
    assert.deepEqual(citeRes.unsafeFindings, []);
    assert.ok(citeRes.texts.includes("<script>evil</script>"));
  });
});
