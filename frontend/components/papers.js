export function renderPapers(element, papers, onSelect, selectedId = '', reasons = {}) {
  element.replaceChildren();
  if (!papers.length) { element.textContent = '当前没有匹配论文。'; return; }
  for (const paper of papers) {
    const card = document.createElement('article'); card.className = 'paper';
    card.dataset.paperId = paper.paper_id;
    if (paper.paper_id === selectedId) card.classList.add('paper-selected');
    const title = document.createElement('h3');
    if (paper.url) {
      const link = document.createElement('a'); link.href = paper.url;
      link.target = '_blank'; link.rel = 'noopener'; link.textContent = paper.title;
      title.append(link);
    } else title.textContent = paper.title;
    const meta = document.createElement('p');
    meta.textContent = `${paper.year || '年份未提供'} · ${paper.has_abstract ? '有摘要' : '无摘要'} · ${(paper.concept_ids || []).length} 个概念命中`;
    card.append(title, meta);
    if (reasons[paper.paper_id]) {
      const reason = document.createElement('p'); reason.textContent = reasons[paper.paper_id]; card.append(reason);
    }
    const button = document.createElement('button');
    button.textContent = paper.paper_id === selectedId ? '当前种子' : '选为种子';
    if (paper.paper_id === selectedId) button.className = 'selected';
    button.addEventListener('click', () => onSelect(paper.paper_id));
    card.append(button); element.append(card);
  }
}
