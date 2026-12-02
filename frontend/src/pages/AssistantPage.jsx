import { useEffect, useRef, useState } from "react";
import { Bot, Send, Sparkles, Trash2, UserRound } from "lucide-react";
import { assistantApi } from "../api/services";
import ErrorAlert from "../components/ErrorAlert";
import {
  assistantErrorMessage,
  assistantMessageValidationError,
  buildAssistantContext,
} from "./assistantChatUtils";

let nextMessageId = 0;

function messageId() {
  nextMessageId += 1;
  return `assistant-message-${nextMessageId}`;
}

export default function AssistantPage() {
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [validationError, setValidationError] = useState("");
  const [retryPayload, setRetryPayload] = useState(null);
  const inFlight = useRef(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, pending, error]);

  const sendMessage = async (
    value,
    { isRetry = false, previousPayload = null } = {}
  ) => {
    if (inFlight.current) return;
    const message = value.trim();
    if (!isRetry) {
      const validationMessage = assistantMessageValidationError(value);
      if (validationMessage) {
        setValidationError(validationMessage);
        return;
      }
    }

    const context =
      previousPayload?.context ?? buildAssistantContext(messages);
    const messageKey = previousPayload?.messageKey ?? messageId();
    const request = { message, context };

    inFlight.current = true;
    setPending(true);
    setError("");
    setValidationError("");
    setRetryPayload(null);

    if (isRetry) {
      setMessages((current) =>
        current.map((item) =>
          item.id === messageKey ? { ...item, status: "pending" } : item
        )
      );
    } else {
      setMessages((current) => [
        ...current,
        { id: messageKey, role: "user", content: message, status: "pending" },
      ]);
      setDraft("");
    }

    try {
      const response = await assistantApi.chat(request);
      setMessages((current) => [
        ...current.map((item) =>
          item.id === messageKey ? { ...item, status: "complete" } : item
        ),
        {
          id: messageId(),
          role: "assistant",
          content: response.answer,
          tools_used: response.tools_used,
        },
      ]);
    } catch (requestError) {
      setMessages((current) =>
        current.map((item) =>
          item.id === messageKey ? { ...item, status: "failed" } : item
        )
      );
      setError(assistantErrorMessage(requestError));
      setRetryPayload({ message, context, messageKey });
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    void sendMessage(draft);
  };

  const handleClear = () => {
    if (!window.confirm("Clear this conversation?")) return;
    setMessages([]);
    setError("");
    setValidationError("");
    setRetryPayload(null);
  };

  return (
    <section className="mx-auto max-w-4xl space-y-5">
      <header className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-indigo-700">Business assistant</p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-950">
            Ask Orbit AI
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Get answers from your current business records.
          </p>
        </div>
        <button
          type="button"
          onClick={handleClear}
          disabled={messages.length === 0 || pending}
          className="inline-flex items-center gap-2 self-start rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 sm:self-auto"
        >
          <Trash2 className="h-4 w-4" />
          Clear conversation
        </button>
      </header>

      <p className="rounded-xl border border-indigo-100 bg-indigo-50 px-4 py-3 text-sm text-indigo-900">
        Read-only assistant: it can summarize business information but cannot
        change records.
      </p>

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div
          className="max-h-[55vh] min-h-64 space-y-5 overflow-y-auto p-4 sm:p-6"
          role="log"
          aria-live="polite"
          aria-label="Assistant conversation"
        >
          {messages.length === 0 ? (
            <div className="flex min-h-52 flex-col items-center justify-center text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-700">
                <Sparkles className="h-6 w-6" />
              </div>
              <p className="mt-4 font-semibold text-slate-900">
                What would you like to know?
              </p>
              <p className="mt-1 max-w-md text-sm text-slate-500">
                Ask about products, stock levels, customers, suppliers, or order
                status.
              </p>
            </div>
          ) : (
            messages.map((message) => {
              const isUser = message.role === "user";
              return (
                <div
                  key={message.id}
                  className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                >
                  {!isUser && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-indigo-700">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}
                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-6 ${
                      isUser
                        ? "bg-indigo-600 text-white"
                        : "border border-slate-200 bg-slate-50 text-slate-800"
                    }`}
                  >
                    <p className="whitespace-pre-wrap break-words">
                      {message.content}
                    </p>
                    {!isUser && message.tools_used?.length > 0 && (
                      <p className="mt-2 border-t border-slate-200 pt-2 text-xs text-slate-500">
                        Read-only sources:{" "}
                        {message.tools_used
                          .map((tool) => tool.replaceAll("_", " "))
                          .join(", ")}
                      </p>
                    )}
                    {isUser && message.status === "failed" && (
                      <p className="mt-1 text-xs text-indigo-100">
                        Response failed; your message is kept above.
                      </p>
                    )}
                  </div>
                  {isUser && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700">
                      <UserRound className="h-4 w-4" />
                    </div>
                  )}
                </div>
              );
            })
          )}
          {pending && (
            <div className="flex items-center gap-3" role="status">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-100 text-indigo-700">
                <Bot className="h-4 w-4" />
              </div>
              <p className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-500">
                Thinking…
              </p>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <div className="border-t border-slate-200 p-4 sm:p-5">
          <ErrorAlert
            message={error}
            onRetry={
              retryPayload
                ? () =>
                    void sendMessage(retryPayload.message, {
                      isRetry: true,
                      previousPayload: retryPayload,
                    })
                : undefined
            }
          />
          {validationError && (
            <p className="mb-3 text-sm text-rose-700" role="alert">
              {validationError}
            </p>
          )}
          <form onSubmit={handleSubmit} className="flex items-end gap-3">
            <label className="sr-only" htmlFor="assistant-message">
              Your message
            </label>
            <textarea
              id="assistant-message"
              value={draft}
              onChange={(event) => {
                setDraft(event.target.value);
                setValidationError("");
              }}
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              disabled={pending}
              maxLength={2_000}
              rows={2}
              placeholder="Ask a business question…"
              className="min-h-12 flex-1 resize-y rounded-xl border border-slate-300 px-3.5 py-3 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 disabled:bg-slate-100"
            />
            <button
              type="submit"
              disabled={pending}
              aria-label={pending ? "Sending message" : "Send message"}
              className="inline-flex h-12 shrink-0 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">
                {pending ? "Sending…" : "Send"}
              </span>
            </button>
          </form>
          <p className="mt-2 text-xs text-slate-400">
            Enter to send · Shift+Enter for a new line
          </p>
        </div>
      </div>
    </section>
  );
}
