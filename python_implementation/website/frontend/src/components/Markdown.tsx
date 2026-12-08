import type { ReactNode } from "react";
import { parseInline, parseMarkdown } from "../lib/markdown";

function renderInline(text: string): ReactNode[] {
  return parseInline(text).map((part, index) => {
    if (part.kind === "bold") {
      return <strong key={index}>{part.value}</strong>;
    }
    if (part.kind === "code") {
      return <code key={index}>{part.value}</code>;
    }
    return <span key={index}>{part.value}</span>;
  });
}

export function Markdown({ source }: { source: string }) {
  const blocks = parseMarkdown(source);
  return (
    <div className="markdown">
      {blocks.map((block, index) => {
        switch (block.type) {
          case "heading":
            return <h4 key={index}>{renderInline(block.text)}</h4>;
          case "list": {
            const items = block.items.map((item, itemIndex) => <li key={itemIndex}>{renderInline(item)}</li>);
            return block.ordered ? <ol key={index}>{items}</ol> : <ul key={index}>{items}</ul>;
          }
          case "table":
            return (
              <div className="table-scroll" key={index}>
                <table className="table">
                  <thead>
                    <tr>
                      {block.header.map((cell, cellIndex) => (
                        <th scope="col" key={cellIndex}>
                          {renderInline(cell)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {block.rows.map((row, rowIndex) => (
                      <tr key={rowIndex}>
                        {row.map((cell, cellIndex) => (
                          <td key={cellIndex}>{renderInline(cell)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          default:
            return <p key={index}>{renderInline(block.text)}</p>;
        }
      })}
    </div>
  );
}
