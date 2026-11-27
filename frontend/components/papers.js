import {paperSource} from './paper-source.js';

export function renderPapers(element, papers, onSelect, selectedId = '', reasons = {}, comparisons = {}) {
  const active = document.activeElement;
  const focusedId = element.contains(active) ? active.closest('[data-paper-id]')?.dataset.paperId : null;
  const scrollTop = element.scrollTop;
  let restoreFocus;
  element.replaceChildren();
  if (!papers.length) { element.textContent = '当前没有匹配论文。'; return; }
  for (const paper of papers) {
    const card = document.createElement('article'); card.className = 'paper';
    card.dataset.paperId = paper.paper_id;
    if (paper.paper_id === selectedId) card.classList.add('paper-selected');
    const title = document.createElement('h3');
    const source = paperSource(paper);
    if (source) {
      const link = document.createElement('a'); link.href = source.url;
      link.title = source.label;
      link.target = '_blank'; link.rel = 'noopener'; link.textContent = paper.title;
      title.append(link);
    } else title.textContent = paper.title;
    const meta = document.createElement('p');
    const authors = (paper.authors || []).slice(0, 2).join('、');
    meta.textContent = [paper.year || '年份未提供', authors, paper.has_abstract ? '有摘要' : '无摘要',
      `${(paper.concept_ids || []).length} 个概念命中`].filter(Boolean).join(' · ');
    card.append(title, meta);
    if (reasons[paper.paper_id]) {
      const reason = document.createElement('p'); reason.textContent = reasons[paper.paper_id]; card.append(reason);
    }
    const comparison = comparisons[paper.paper_id];
    if (comparison) {
      const details = document.createElement('details'); details.className = 'comparison-evidence';
      const summary = document.createElement('summary'); summary.textContent = '比较依据 / Comparison evidence';
      details.append(summary);
      const names = {problems:'研究问题 / Problem', methods:'方法 / Method', applications:'应用场景 / Application'};
      for (const [label, entries] of [
        [`原论文 · ${names[comparison.target_field]}`, comparison.seed_target],
        [`推荐论文 · ${names[comparison.target_field]}`, comparison.candidate_target],
        [`原论文 · ${names[comparison.difference_field]}`, comparison.seed_difference],
        [`推荐论文 · ${names[comparison.difference_field]}`, comparison.candidate_difference],
      ]) {
        const heading = document.createElement('p'); heading.className = 'comparison-label'; heading.textContent = label; details.append(heading);
        for (const entry of entries || []) {
          const value = document.createElement('p'); value.textContent = entry.label;
          const quote = document.createElement('blockquote'); quote.textContent = entry.evidence;
          details.append(value, quote);
        }
      }
      card.append(details);
    }
    const button = document.createElement('button');
    button.textContent = paper.paper_id === selectedId ? '当前种子' : '选为种子';
    button.setAttribute('aria-pressed', String(paper.paper_id === selectedId));
    if (paper.paper_id === selectedId) button.className = 'selected';
    button.addEventListener('click', () => onSelect(paper.paper_id));
    card.append(button); element.append(card);
    if (paper.paper_id === focusedId) restoreFocus = active.tagName === 'A' ? title.firstElementChild : button;
  }
  element.scrollTop = scrollTop;
  restoreFocus?.focus({preventScroll: true});
}
