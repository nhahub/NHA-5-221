import { describe, expect, it } from "vitest";
import { extractChatText } from "./chat";

describe("extractChatText", () => {
  it("reads the output field returned by the n8n chat trigger", () => {
    expect(extractChatText({ output: "Hello" })).toBe("Hello");
  });

  it("falls back to other text fields", () => {
    expect(extractChatText({ text: "Fallback" })).toBe("Fallback");
  });

  it("returns an empty string for unusable bodies", () => {
    expect(extractChatText({})).toBe("");
    expect(extractChatText(null)).toBe("");
    expect(extractChatText({ output: "   " })).toBe("");
  });
});
