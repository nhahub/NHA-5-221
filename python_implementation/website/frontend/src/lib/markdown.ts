export type Block =
  | { type: "heading"; text: string }
  | { type: "paragraph"; text: string }
  | { type: "list"; ordered: boolean; items: string[] }
  | { type: "table"; header: string[]; rows: string[][] };

export interface InlinePart {
  kind: "text" | "bold" | "code";
  value: string;
}

const LIST_PATTERN = /^\s*([-*]|\d+\.)\s+/;
const HEADING_PATTERN = /^#{1,4}\s+/;
const TABLE_SEPARATOR_PATTERN = /^\|?[\s:|-]+\|?$/;

function splitCells(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  return trimmed.split("|").map((cell) => cell.trim());
}

function isTableLine(line: string): boolean {
  return line.trim().startsWith("|");
}

function startsNewBlock(line: string): boolean {
  return line.trim() === "" || isTableLine(line) || LIST_PATTERN.test(line) || HEADING_PATTERN.test(line);
}

export function parseMarkdown(source: string): Block[] {
  const lines = source.replace(/\r/g, "").split("\n");
  const blocks: Block[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];

    if (line.trim() === "") {
      index += 1;
      continue;
    }

    if (isTableLine(line)) {
      const tableLines: string[] = [];
      while (index < lines.length && isTableLine(lines[index])) {
        tableLines.push(lines[index]);
        index += 1;
      }
      if (tableLines.length >= 2 && TABLE_SEPARATOR_PATTERN.test(tableLines[1].trim())) {
        blocks.push({
          type: "table",
          header: splitCells(tableLines[0]),
          rows: tableLines.slice(2).map(splitCells),
        });
      } else {
        blocks.push({ type: "paragraph", text: tableLines.join(" ") });
      }
      continue;
    }

    if (HEADING_PATTERN.test(line)) {
      blocks.push({ type: "heading", text: line.replace(HEADING_PATTERN, "").trim() });
      index += 1;
      continue;
    }

    if (LIST_PATTERN.test(line)) {
      const ordered = /^\s*\d+\./.test(line);
      const items: string[] = [];
      while (index < lines.length && LIST_PATTERN.test(lines[index])) {
        items.push(lines[index].replace(LIST_PATTERN, "").trim());
        index += 1;
      }
      blocks.push({ type: "list", ordered, items });
      continue;
    }

    const paragraphLines: string[] = [];
    while (index < lines.length && !startsNewBlock(lines[index])) {
      paragraphLines.push(lines[index].trim());
      index += 1;
    }
    blocks.push({ type: "paragraph", text: paragraphLines.join(" ") });
  }

  return blocks;
}

export function parseInline(text: string): InlinePart[] {
  const pieces = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).filter((piece) => piece !== "");
  return pieces.map((piece): InlinePart => {
    if (piece.startsWith("**") && piece.endsWith("**") && piece.length > 4) {
      return { kind: "bold", value: piece.slice(2, -2) };
    }
    if (piece.startsWith("`") && piece.endsWith("`") && piece.length > 2) {
      return { kind: "code", value: piece.slice(1, -1) };
    }
    return { kind: "text", value: piece };
  });
}
