/**
 * Safe lightweight Markdown renderer using pure React elements (no HTML injection).
 * Supports **bold**, *italic*, inline `code`, bullet lists, numbered lists, and paragraphs.
 */

function renderInlineSegments(text, keyPrefix) {
  const parts = String(text || '').split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={key} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={key} className="italic opacity-90">
          {part.slice(1, -1)}
        </em>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={key}
          className="rounded bg-[#E9EFEA] px-1 py-0.5 font-mono text-[12px] text-[#142D25]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <span key={key}>{part}</span>;
  });
}

export default function BuddyMarkdown({ text }) {
  const lines = String(text || '').split(/\r?\n/);
  const blocks = [];
  let listItems = [];

  const flushList = () => {
    if (listItems.length > 0) {
      blocks.push({ type: 'list', items: listItems });
      listItems = [];
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      flushList();
      continue;
    }
    if (/^[-*•]\s+/.test(line)) {
      listItems.push(line.replace(/^[-*•]\s+/, ''));
    } else if (/^\d+\.\s+/.test(line)) {
      listItems.push(line.replace(/^\d+\.\s+/, ''));
    } else {
      flushList();
      blocks.push({ type: 'p', text: line.replace(/^#{1,3}\s+/, '') });
    }
  }
  flushList();

  return (
    <div className="space-y-2 text-sm leading-relaxed">
      {blocks.map((block, bIdx) => {
        if (block.type === 'list') {
          return (
            <ul key={`blk-${bIdx}`} className="list-disc space-y-1 pl-5">
              {block.items.map((item, iIdx) => (
                <li key={`li-${bIdx}-${iIdx}`}>
                  {renderInlineSegments(item, `li-${bIdx}-${iIdx}`)}
                </li>
              ))}
            </ul>
          );
        }
        return (
          <p key={`blk-${bIdx}`}>
            {renderInlineSegments(block.text, `p-${bIdx}`)}
          </p>
        );
      })}
    </div>
  );
}
