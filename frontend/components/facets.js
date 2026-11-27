export function renderFacets(element, data) {
  element.replaceChildren();
  if (data.status !== 'ready') {
    element.textContent = '尚无抽取结果。可先运行离线分面抽取。';
    return;
  }
  const source = document.createElement('p');
  source.textContent = `分面来源：${data.source || '未记录'}`;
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
      const box = document.createElement('div');
      box.className = 'facet';
      const title = document.createElement('div');
      title.textContent = facet.label;
      const evidence = document.createElement('blockquote');
      evidence.textContent = facet.evidence;
      box.append(title, evidence);
      element.append(box);
    }
  }
}
