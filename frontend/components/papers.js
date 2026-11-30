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
    const firstHit = paper.retrieval_hits?.[0];
    if (firstHit) {
      const origin = document.createElement('p');
      origin.className = 'paper-origin';
      origin.textContent = `采集来源：“${firstHit.query}”第 ${firstHit.page} 页第 ${firstHit.rank} 位${paper.retrieval_hits.length > 1 ? `（共 ${paper.retrieval_hits.length} 次命中）` : ''}`;
      card.append(origin);
    }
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
      const contribution = document.createElement('p');
      contribution.className = 'paper-contribution';
      contribution.textContent = info.strategy === 'relevance'
        ? `本话题优先阅读第 ${info.selection_rank} 篇 · 主题相关度 ${s.relevance.toFixed(3)}`
        : `导览入选第 ${info.selection_rank} 篇 · 新增 ${s.new_subtopic_count} 个下位话题、${s.new_concept_count} 个概念` +
          (s.new_subtopic_ids?.length ? `：${s.new_subtopic_ids.map(conceptLabel).join('、')}` : '');
      card.append(contribution);
      rankBody.textContent = info.strategy === 'relevance'
        ? `本话题精选第 ${info.selection_rank} 位；按标题和摘要与当前话题的 TF-IDF 相似度排序，相似度 ${s.relevance.toFixed(3)}。若相似度为 0，该论文由当前话题的在线检索带入，仍需人工核验。`
        : `导览入选第 ${info.selection_rank} 篇；只考虑主题相似度达到当前候选最高值 35% 的论文。选择分 ${s.selection_score.toFixed(3)} = 0.65 × 主题相似度 ${s.relevance.toFixed(3)} − 0.25 × 与已选论文最大相似度 ${s.redundancy.toFixed(3)} + 0.10 × min(新增概念 ${s.new_concept_count}, 2) + 0.15 × min(新增下位话题 ${s.new_subtopic_count}, 1)。` +
          (s.new_subtopic_ids?.length ? ` 新覆盖话题：${s.new_subtopic_ids.map(conceptLabel).join('、')}。` : ' 未新增下位话题。') +
          (s.new_concept_ids.length ? ` 新增概念：${s.new_concept_ids.map(conceptLabel).join('、')}。` : ' 没有新增已映射概念。');
    } else if (info?.strategy === 'library_relevance') {
      const relevance = document.createElement('p');
      relevance.className = 'paper-relevance';
      relevance.textContent = `当前话题第 ${info.selection_rank} 位 · 相关性 ${info.score.toFixed(3)}`;
      card.append(relevance);
      rankBody.textContent = `当前话题相关性第 ${info.selection_rank} 位；分数 ${info.score.toFixed(3)} = 0.55 × 标题相似度 ${info.title_similarity.toFixed(3)} + 0.35 × 摘要相似度 ${info.abstract_similarity.toFixed(3)} + CSO 加分 ${info.concept_bonus.toFixed(2)}（${info.concept_reason}）。这是对已保存候选的本地重排，不是 Acemap 原始名次，也未经过人工相关性核验。`;
    } else if (info) {
      rankBody.textContent = `推荐列表第 ${index + 1} 位；${info.reason || '按当前推荐方式计算'}。` +
        (Number.isFinite(info.score) ? ` 分数 ${info.score.toFixed(4)}。` : '');
    } else if (reasons[paper.paper_id]) {
      rankBody.textContent = `本地查找结果第 ${index + 1} 位：${reasons[paper.paper_id]}。按标题、DOI 或作者匹配规则排序，不使用 Pilot 图谱融合分数。`;
    } else {
      rankBody.textContent = `论文库第 ${index + 1} 条按多次查询写入本地快照的先后显示；不是 Acemap 对当前领域词的原始排名，也未按领域相关性重新排序。`;
    }
    rankDetails.append(rankBody);
    card.append(conceptDetails, rankDetails);
    const comparison = comparisons[paper.paper_id];
    if (comparison) {
      const details = document.createElement('details'); details.className = 'comparison-evidence';
      const summary = document.createElement('summary');
      const targetName = comparison.target_field === 'problems' ? '研究问题' : '方法';
      const differenceName = comparison.difference_field === 'methods' ? '方法' : '应用场景';
      summary.textContent = `比较依据：${targetName}文本相似度 ${comparison.target_similarity.toFixed(3)}，${differenceName}文本相似度 ${comparison.difference_similarity.toFixed(3)}`;
      details.append(summary);
      const note = document.createElement('p');
      note.textContent = `相似度由标题和摘要的分面标签计算。相近项至少为 ${comparison.min_target_similarity.toFixed(2)}，差异项低于 ${comparison.max_difference_similarity.toFixed(2)}，且差异项标签须不同。请结合原文证据判断关联。分面来源：原论文 ${comparison.seed_source || '未记录'}，推荐论文 ${comparison.candidate_source || '未记录'}。`;
      details.append(note);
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
