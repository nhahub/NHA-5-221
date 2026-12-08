import { describe, expect, it } from "vitest";
import { filterCommands, PAGE_COMMANDS } from "./commands";

describe("filterCommands", () => {
  it("returns every page for an empty query", () => {
    expect(filterCommands("  ")).toHaveLength(PAGE_COMMANDS.length);
  });

  it("matches labels, descriptions and keywords", () => {
    expect(filterCommands("chat").map((command) => command.id)).toEqual(["assistant"]);
    expect(filterCommands("LIMITATIONS").map((command) => command.id)).toEqual(["methodology"]);
    expect(filterCommands("classify").map((command) => command.id)).toEqual(["predict"]);
  });

  it("returns nothing when no page matches", () => {
    expect(filterCommands("zzz")).toHaveLength(0);
  });
});
