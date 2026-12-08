import { describe, expect, it } from "vitest";
import { parseInline, parseMarkdown } from "./markdown";

describe("markdown", () => {
  it("parses a table with a header and rows", () => {
    const source = "| State | Records |\n|---|---|\n| CA | 1,741,433 |\n| FL | 880,192 |";
    const blocks = parseMarkdown(source);
    expect(blocks).toEqual([
      { type: "table", header: ["State", "Records"], rows: [["CA", "1,741,433"], ["FL", "880,192"]] },
    ]);
  });

  it("parses paragraphs and lists", () => {
    const blocks = parseMarkdown("Intro line\n\n- first\n- second\n\n1. one\n2. two");
    expect(blocks[0]).toEqual({ type: "paragraph", text: "Intro line" });
    expect(blocks[1]).toEqual({ type: "list", ordered: false, items: ["first", "second"] });
    expect(blocks[2]).toEqual({ type: "list", ordered: true, items: ["one", "two"] });
  });

  it("splits bold and code segments", () => {
    expect(parseInline("a **b** `c`")).toEqual([
      { kind: "text", value: "a " },
      { kind: "bold", value: "b" },
      { kind: "text", value: " " },
      { kind: "code", value: "c" },
    ]);
  });

  it("never produces markup from raw html", () => {
    const blocks = parseMarkdown("<script>alert(1)</script>");
    expect(blocks).toEqual([{ type: "paragraph", text: "<script>alert(1)</script>" }]);
  });
});
