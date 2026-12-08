import { useEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import { sendChatMessage } from "../api/chat";
import { toMessage } from "../lib/errors";
import { Icon } from "./Icons";
import { Markdown } from "./Markdown";

type Role = "user" | "assistant" | "error";

interface ChatMessage {
  id: number;
  role: Role;
  text: string;
}

const MAX_LENGTH = 500;
const SUGGESTIONS = [
  "Which 5 states have the most recorded accidents?",
  "How are the four severity classes distributed overall?",
  "At what hours are records most frequent?",
  "How do recorded counts vary by year?",
  "What are the limitations of this dataset?",
];

function createSessionId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `session-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function ChatPanel() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const sessionId = useRef(createSessionId());
  const nextId = useRef(1);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages, pending]);

  const append = (role: Role, text: string) => {
    const message: ChatMessage = { id: nextId.current, role, text };
    nextId.current += 1;
    setMessages((previous) => [...previous, message]);
  };

  const send = async (text: string) => {
    const question = text.trim();
    if (question === "" || pending) {
      return;
    }
    append("user", question);
    setDraft("");
    setPending(true);
    try {
      append("assistant", await sendChatMessage(sessionId.current, question));
    } catch (error) {
      append("error", toMessage(error));
    } finally {
      setPending(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void send(draft);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void send(draft);
    }
  };

  return (
    <div className="chat">
      <div className="chat-log" role="log" aria-live="polite" aria-label="Conversation with the assistant">
        {messages.length === 0 ? (
          <div className="chat-empty">
            <p>Ask about recorded accident counts, or request a severity category prediction.</p>
            <div className="chips">
              {SUGGESTIONS.map((suggestion) => (
                <button type="button" className="chip" key={suggestion} onClick={() => void send(suggestion)}>
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        ) : null}
        {messages.map((message) => (
          <div key={message.id} className={`bubble bubble-${message.role}`}>
            {message.role === "assistant" ? <Markdown source={message.text} /> : <p>{message.text}</p>}
          </div>
        ))}
        {pending ? (
          <div className="bubble bubble-assistant" role="status">
            <span className="typing">Looking up verified results…</span>
          </div>
        ) : null}
        <div ref={endRef} />
      </div>
      <form className="chat-form" onSubmit={handleSubmit}>
        <label className="visually-hidden" htmlFor="chat-input">
          Your question
        </label>
        <textarea
          id="chat-input"
          value={draft}
          rows={2}
          maxLength={MAX_LENGTH}
          placeholder="Type your question"
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleKeyDown}
        />
        <button type="submit" className="button button-primary" disabled={pending || draft.trim() === ""}>
          <Icon name="send" size={14} />
          <span>Send</span>
        </button>
      </form>
      <p className="muted small">
        Numbers come from the project API through an n8n workflow. Messages are processed by n8n and its language-model provider, so do not enter personal data.
      </p>
    </div>
  );
}
