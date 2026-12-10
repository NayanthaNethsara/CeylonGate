import type { ReactNode } from "react";

function renderInline(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={index} className="font-semibold text-foreground">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={index}
          className="rounded-md border bg-muted px-1.5 py-0.5 font-mono text-[12px] text-foreground"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return part;
  });
}

export function FormattedText({ text }: { text: string }) {
  const lines = text.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let listItems: { ordered: boolean; items: string[] } | null = null;

  function flushList(keyPrefix: string) {
    if (!listItems) {
      return;
    }
    const Tag = listItems.ordered ? "ol" : "ul";
    const listClass = listItems.ordered
      ? "list-decimal space-y-1.5 pl-5 text-[15px] leading-relaxed marker:text-muted-foreground"
      : "list-disc space-y-1.5 pl-5 text-[15px] leading-relaxed marker:text-muted-foreground";
    blocks.push(
      <Tag key={keyPrefix} className={listClass}>
        {listItems.items.map((item, idx) => (
          <li key={idx}>{renderInline(item)}</li>
        ))}
      </Tag>,
    );
    listItems = null;
  }

  lines.forEach((rawLine, index) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(`list-${index}`);
      return;
    }

    const headingMatch = line.match(/^#{1,3}\s+(.+)$/);
    if (headingMatch) {
      flushList(`list-${index}`);
      blocks.push(
        <h4
          key={`h-${index}`}
          className="pt-2 text-[15px] font-semibold tracking-tight text-foreground"
        >
          {renderInline(headingMatch[1])}
        </h4>,
      );
      return;
    }

    const unorderedMatch = line.match(/^[-*]\s+(.+)$/);
    if (unorderedMatch) {
      if (listItems && listItems.ordered) {
        flushList(`list-${index}`);
      }
      if (!listItems) {
        listItems = { ordered: false, items: [] };
      }
      listItems.items.push(unorderedMatch[1]);
      return;
    }

    const orderedMatch = line.match(/^\d+\.\s+(.+)$/);
    if (orderedMatch) {
      if (listItems && !listItems.ordered) {
        flushList(`list-${index}`);
      }
      if (!listItems) {
        listItems = { ordered: true, items: [] };
      }
      listItems.items.push(orderedMatch[1]);
      return;
    }

    flushList(`list-${index}`);
    blocks.push(
      <p key={`p-${index}`} className="text-[15px] leading-relaxed">
        {renderInline(line)}
      </p>,
    );
  });

  flushList("list-end");

  return <div className="space-y-2.5">{blocks}</div>;
}
