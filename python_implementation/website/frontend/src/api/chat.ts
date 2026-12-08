import { ApiError } from "./client";

export const CHAT_URL = "/chat";
const CHAT_TIMEOUT_MS = 120000;

export function extractChatText(body: unknown): string {
  if (typeof body === "string") {
    return body;
  }
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    for (const key of ["output", "text", "response", "message"]) {
      const value = record[key];
      if (typeof value === "string" && value.trim() !== "") {
        return value;
      }
    }
  }
  return "";
}

export async function sendChatMessage(sessionId: string, text: string): Promise<string> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), CHAT_TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(CHAT_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "sendMessage", sessionId, chatInput: text }),
      signal: controller.signal,
    });
  } catch {
    throw new ApiError("The assistant is unreachable. Check that n8n is running and the workflow is published.", 0);
  } finally {
    window.clearTimeout(timer);
  }
  if (!response.ok) {
    throw new ApiError(
      `The assistant could not answer (status ${response.status}). If this repeats, wait a minute and try again.`,
      response.status,
    );
  }
  const reply = extractChatText(await response.json());
  if (reply === "") {
    throw new ApiError("The assistant returned an empty answer. Please rephrase your question.", response.status);
  }
  return reply;
}
