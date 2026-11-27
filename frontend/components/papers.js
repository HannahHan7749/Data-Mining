import {paperSource} from './paper-source.js';

const conceptLabel = id => decodeURIComponent(id.split('/').pop()).replaceAll('_', ' ');

export function renderPapers(element, papers, onSelect, selectedId = '', reasons = {}, comparisons = {}, ranking = {}) {
  const active = document.activeElement;
  const focusedId = element.contains(active) ? active.closest('[data-paper-id]')?.dataset.paperId : null;
  const scrollTop = element.scrollTop;
  let restoreFocus;
  element.replaceChildren();
  if (!papers.length) { element.textContent = '当前没有匹配论文。'; return; }
  for (const [index, paper] of papers.entries()) {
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
    meta.textContent = [paper.year || '年份未提供', authors].filter(Boolean).join(' · ');
    card.append(title, meta);
    const conceptDetails = document.createElement('details');
    conceptDetails.className = 'paper-explanation';
    const conceptSummary = document.createElement('summary');
    conceptSummary.textContent = `${(paper.concept_ids || []).length} 个 CSO 概念命中`;
    conceptDetails.append(conceptSummary);
    const conceptBody = document.createElement('p');
    conceptBody.textContent = paper.concept_ids?.length
      ? paper.concept_ids.map(conceptLabel).join(' · ')
      : '标题和摘要中尚未匹配到当前领域的 CSO 概念；这不等于论文不相关。';
    conceptDetails.append(conceptBody);
    const rankDetails = document.createElement('details');
    rankDetails.className = 'paper-explanation';
    const rankSummary = document.createElement('summary');
    rankSummary.textContent = '为什么排在这里';
    rankDetails.append(rankSummary);
    const rankBody = document.createElement('p');
    const info = ranking[paper.paper_id];
    if (info?.selection) {
      const s = info.selection;
      rankBody.textContent = info.strategy === 'relevance'
        ? `叶子话题阅读清单第 ${info.selection_rank} 位；仅按标题和摘要与当前话题的 TF-IDF 相似度排序，相似度 ${s.relevance.toFixed(3)}。若相似度为 0，该论文是由当前话题的在线检索带入的候选，仍需人工核验。`
        : `阅读清单第 ${info.selection_rank} 位；选择分 ${s.selection_score.toFixed(3)} = 0.65 × 主题相似度 ${s.relevance.toFixed(3)} − 0.25 × 与已选论文最大相似度 ${s.redundancy.toFixed(3)} + 0.10 × min(新增概念 ${s.new_concept_count}, 2) + 0.15 × min(新增下位话题 ${s.new_subtopic_count}, 1)。` +
          (s.new_subtopic_ids?.length ? ` 新覆盖话题：${s.new_subtopic_ids.map(conceptLabel).join('、')}。` : ' 未新增下位话题。') +
          (s.new_concept_ids.length ? ` 新增概念：${s.new_concept_ids.map(conceptLabel).join('、')}。` : ' 没有新增已映射概念。');
    } else if (info) {
      rankBody.textContent = `推荐列表第 ${index + 1} 位；${info.reason || '按当前推荐方式计算'}。` +
        (Number.isFinite(info.score) ? ` 分数 ${info.score.toFixed(4)}。` : '');
    } else if (reasons[paper.paper_id]) {
      rankBody.textContent = `本地查找结果第 ${index + 1} 位：${reasons[paper.paper_id]}。按标题、DOI 或作者匹配规则排序，不使用 Pilot 图谱融合分数。`;
    } else {
      rankBody.textContent = '论文库沿用 Acemap 候选写入快照的顺序；这里没有按相关性重新排序。';
    }
    rankDetails.append(rankBody);
    card.append(conceptDetails, rankDetails);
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
