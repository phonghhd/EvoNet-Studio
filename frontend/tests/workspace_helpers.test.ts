import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  JSON_SCHEMA_PRESETS,
  ROLE_PRESETS,
  WORKSPACE_STARTERS,
  buildChatStreamPayload,
  buildMcpStreamPayload,
  estimateSpeedLabel,
  parseFiniteNum,
  parseJsonSchemaText,
} from "../src/components/workspace/WorkspaceHelpers";
import { DICT } from "../src/i18n";

describe("WorkspaceHelpers pure utilities & i18n key integrity", () => {
  it("parseFiniteNum preserves zero and falls back on blank or NaN values", () => {
    assert.equal(parseFiniteNum("0", 0.7), 0);
    assert.equal(parseFiniteNum("0.0", 0.7), 0);
    assert.equal(parseFiniteNum("1.25", 0.7), 1.25);
    assert.equal(parseFiniteNum("", 0.7), 0.7);
    assert.equal(parseFiniteNum("not-a-number", 0.7), 0.7);
  });

  it("parseJsonSchemaText accepts valid JSON objects and rejects arrays or invalid JSON", () => {
    const ok = parseJsonSchemaText('{"type":"object","properties":{"a":{"type":"string"}}}');
    assert.equal(ok.ok, true);
    if (ok.ok) assert.equal(ok.value.type, "object");

    const arr = parseJsonSchemaText("[1, 2, 3]");
    assert.equal(arr.ok, false);

    const bad = parseJsonSchemaText("{broken json");
    assert.equal(bad.ok, false);
  });

  it("builds valid chat and MCP payloads with temperature=0 preserved and history capped to 12", () => {
    const history = Array.from({ length: 15 }, (_, i) => ({
      role: (i % 2 === 0 ? "user" : "assistant") as "user" | "assistant",
      content: `msg-${i}`,
    }));
    const chatPayload = buildChatStreamPayload({
      message: "Hello",
      history,
      chatId: "chat-1",
      tenantId: "tenant-a",
      enableMemgpt: true,
      enableRag: true,
      form: {
        backend: "ollama",
        modelPath: "qwen3:8b",
        baseUrl: "",
        apiKey: "",
        systemPrompt: "  You are helpful.  ",
        temperature: "0",
        topP: "0.95",
        maxTokens: "2048",
        repPenalty: "1.05",
      },
      images: [],
      responseSchema: null,
      responseSchemaName: "document_summary",
    });

    assert.equal(chatPayload.temperature, 0);
    assert.equal(chatPayload.system_prompt, "You are helpful.");
    assert.equal((chatPayload.history as unknown[]).length, 12);
    assert.equal(chatPayload.show_speed, true);

    const mcpPayload = buildMcpStreamPayload({
      message: "Run tool",
      tenantId: "",
      images: [],
      responseSchema: { type: "object" },
      responseSchemaName: "contract_extract",
    });
    assert.equal(mcpPayload.tenant_id, null);
    assert.equal(mcpPayload.max_steps, 4);
    assert.equal(mcpPayload.response_schema_name, "contract_extract");

    assert.match(estimateSpeedLabel("one two three four five", 500), /tok\/s/);
  });

  it("all preset and starter label keys resolve in frontend DICT", () => {
    for (const preset of Object.values(ROLE_PRESETS)) {
      assert.ok(preset.labelKey in DICT, `Missing DICT key ${preset.labelKey}`);
    }
    for (const schema of Object.values(JSON_SCHEMA_PRESETS)) {
      assert.ok(schema.labelKey in DICT, `Missing DICT key ${schema.labelKey}`);
      const parsed = parseJsonSchemaText(schema.schema);
      assert.equal(parsed.ok, true, `Invalid preset JSON schema for ${schema.name}`);
    }
    for (const starter of WORKSPACE_STARTERS) {
      assert.ok(starter.titleKey in DICT, `Missing DICT key ${starter.titleKey}`);
      assert.ok(starter.subKey in DICT, `Missing DICT key ${starter.subKey}`);
    }
  });
});
