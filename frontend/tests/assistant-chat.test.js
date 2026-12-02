import assert from "node:assert/strict";
import { test } from "node:test";

import {
  assistantErrorMessage,
  assistantMessageValidationError,
  buildAssistantContext,
} from "../src/pages/assistantChatUtils.js";

test("assistant context is bounded to six completed messages of at most 1000 characters", () => {
  const messages = Array.from({ length: 9 }, (_, index) => ({
    role: index % 2 === 0 ? "user" : "assistant",
    content: `${index}`.repeat(1_200),
  }));
  messages[7].status = "failed";
  messages[8].status = "pending";

  const context = buildAssistantContext(messages);

  assert.equal(context.length, 6);
  assert.ok(context.every((item) => item.content.length <= 1_000));
  assert.ok(context.reduce((total, item) => total + item.content.length, 0) <= 6_000);
  assert.ok(context.every((item) => item.content[0] !== "7" && item.content[0] !== "8"));
});

test("assistant input validation rejects empty or whitespace-only messages", () => {
  assert.equal(assistantMessageValidationError(""), "Enter a message before sending.");
  assert.equal(assistantMessageValidationError("   "), "Enter a message before sending.");
  assert.equal(assistantMessageValidationError("What is in stock?"), "");
});

test("assistant errors show safe configuration and provider guidance", () => {
  assert.match(
    assistantErrorMessage({
      response: {
        status: 503,
        data: { detail: "Gemini is not configured. Set GEMINI_API_KEY." },
      },
    }),
    /configure Gemini/
  );
  assert.match(
    assistantErrorMessage({
      response: { status: 503, data: { detail: "private provider detail" } },
    }),
    /temporarily unavailable/
  );
  assert.doesNotMatch(
    assistantErrorMessage({
      response: { status: 503, data: { detail: "private provider detail" } },
    }),
    /private provider detail/
  );
});

test("assistant network and timeout errors do not reveal internal details", () => {
  assert.match(
    assistantErrorMessage({ code: "ECONNABORTED" }),
    /timed out/
  );
  assert.match(
    assistantErrorMessage({ code: "ERR_NETWORK", message: "secret or stack trace" }),
    /Could not connect/
  );
  assert.match(
    assistantErrorMessage({ code: "ASSISTANT_INVALID_RESPONSE" }),
    /unexpected response/
  );
});
