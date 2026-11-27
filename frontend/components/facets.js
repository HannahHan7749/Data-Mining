export function renderFacets(element, data) {
  element.replaceChildren();
  if (data.status !== 'ready') {
    element.textContent = '尚无分面结果。可点击上方按钮分析当前论文；整体相似和作者探索仍可使用。';
    return;
  }
  const source = document.createElement('p');
  const name = data.source === 'heuristic' ? '规则抽取，待人工核验'
    : data.source?.startsWith('api:') ? `模型抽取（${data.source.slice(4)}）` : data.source || '未记录';
  source.textContent = `分面来源：${name}`;
  element.append(source);
  for (const [key, label] of [['problems', '研究问题'], ['methods', '主要方法'], ['applications', '应用场景']]) {
    const heading = document.createElement('strong');
    heading.textContent = label;
    element.append(heading);
    if (!(data[key] || []).length) {
      const missing = document.createElement('p');
      missing.textContent = data.source === 'heuristic'
        ? '规则基线未匹配到此项；不代表论文没有相关内容。'
        : '本次抽取未保留此项：可能未提供内容，或证据未通过原文匹配。';
      element.append(missing);
    }
    for (const facet of data[key] || []) {
      const box = document.createElement('details');
      box.className = 'facet';
      box.open = true;
      const title = document.createElement('summary');
      title.textContent = facet.evidence.trim().startsWith(facet.label.trim()) ? '原文证据' : facet.label;
      const evidence = document.createElement('blockquote');
      evidence.textContent = facet.evidence;
      box.append(title, evidence);
      element.append(box);
    }
  }
}
