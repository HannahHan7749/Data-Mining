// Render the small Markdown subset used by model answers with DOM nodes.
// Model text is never passed to innerHTML.
function appendInline(parent, value, onCitation) {
  const pattern = /(\*\*[\s\S]+?\*\*|\[(\d{1,2})\])/g;
  let cursor = 0;
  for (const match of value.matchAll(pattern)) {
    if (match.index > cursor) parent.append(document.createTextNode(value.slice(cursor, match.index)));
    if (match[2]) {
      const number = Number(match[2]);
      const citation = document.createElement('button');
      citation.type = 'button';
      citation.className = 'research-citation';
      citation.textContent = `[${number}]`;
      citation.title = `查看来源论文 ${number}`;
      citation.setAttribute('aria-label', `查看来源论文 ${number}`);
      citation.addEventListener('click', () => onCitation(number));
      parent.append(citation);
    } else {
      const strong = document.createElement('strong');
      appendInline(strong, match[0].slice(2, -2), onCitation);
      parent.append(strong);
    }
    cursor = match.index + match[0].length;
  }
  if (cursor < value.length) parent.append(document.createTextNode(value.slice(cursor)));
}

export function renderResearchText(container, markdown, onCitation) {
  container.replaceChildren();
  const lines = String(markdown || '').replaceAll('\r\n', '\n').split('\n');
  let paragraph = [];
  let list = null;
  let listType = '';
  const flushParagraph = () => {
    if (!paragraph.length) return;
    const element = document.createElement('p');
    appendInline(element, paragraph.join(' '), onCitation);
    container.append(element);
    paragraph = [];
  };
  for (const raw of lines) {
    const line = raw.trim();
    // Blank lines are common between model-written list items. Keep the
    // current list until a different block actually begins.
    if (!line) { flushParagraph(); continue; }
    const heading = line.match(/^(#{1,4})\s+(.+)$/);
    if (heading) {
      flushParagraph(); list = null; listType = '';
      const level = Math.min(4, heading[1].length + 1);
      const element = document.createElement(`h${level}`);
      appendInline(element, heading[2], onCitation);
      container.append(element);
      continue;
    }
    if (/^([-*_])\1{2,}$/.test(line)) {
      flushParagraph(); list = null; listType = '';
      container.append(document.createElement('hr'));
      continue;
    }
    const item = line.match(/^(?:([-*])\s+|(\d+)\.\s+)(.+)$/);
    if (item) {
      flushParagraph();
      const type = item[2] ? 'ol' : 'ul';
      if (listType !== type || !list) {
        list = document.createElement(type); container.append(list); listType = type;
        if (type === 'ol') list.start = Number(item[2]);
      }
      const element = document.createElement('li');
      appendInline(element, item[3], onCitation); list.append(element);
      continue;
    }
    if (line.startsWith('> ')) {
      flushParagraph(); list = null; listType = '';
      const element = document.createElement('blockquote');
      appendInline(element, line.slice(2), onCitation); container.append(element);
      continue;
    }
    list = null; listType = '';
    paragraph.push(line);
  }
  flushParagraph();
}
