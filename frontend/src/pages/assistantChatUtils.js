const MAX_CONTEXT_MESSAGES = 6;
const MAX_CONTEXT_MESSAGE_LENGTH = 1_000;

export function buildAssistantContext(messages) {
  return messages
    .filter(
      (message) =>
        (message.role === "user" || message.role === "assistant") &&
        message.status !== "pending" &&
        message.status !== "failed"
    )
    .slice(-MAX_CONTEXT_MESSAGES)
    .map(({ role, content }) => ({
      role,
      content: String(content).slice(0, MAX_CONTEXT_MESSAGE_LENGTH),
    }))
    .filter((message) => message.content.trim().length > 0);
}

export function assistantErrorMessage(error) {
  if (error?.code === "ASSISTANT_INVALID_RESPONSE") {
    return "The assistant returned an unexpected response. Please retry.";
  }

  const status = error?.response?.status;
  const detail = String(error?.response?.data?.detail ?? "");
  if (status === 503 && /GEMINI_API_KEY|not configured/i.test(detail)) {
    return "The assistant is not configured yet. Ask an administrator to configure Gemini.";
  }
  if (status === 503) {
    return "The assistant provider is temporarily unavailable. Please retry.";
  }
  if (status === 504 || error?.code === "ECONNABORTED") {
    return "The assistant request timed out. Please retry.";
  }
  if (status === 401) {
    return "Your session has expired. Sign in again to continue.";
  }
  if (status === 403) {
    return "You do not have permission to use the assistant.";
  }
  if (status === 422) {
    return "The message or conversation is too long or invalid. Shorten it and retry.";
  }
  if (!status) {
    return "Could not connect to the assistant service. Check your connection and retry.";
  }
  return "The assistant could not respond. Please retry.";
}

export function assistantMessageValidationError(message) {
  return message.trim() ? "" : "Enter a message before sending.";
}
