// Prefer persistent DOI links; label repositories and indexes explicitly.
export function paperSource(paper) {
  const doi = (paper.doi || '').trim().replace(/^(?:https?:\/\/(?:dx\.)?doi\.org\/|doi:)/i, '');
  if (/^10\.\d{4,9}\/.+/i.test(doi)) {
    const url = 'https://doi.org/' + encodeURI(doi).replaceAll('#', '%23').replaceAll('?', '%3F');
    return {url, label: doi.toLowerCase().startsWith('10.48550/arxiv.') ? '打开 arXiv 预印本 ↗' : '打开 DOI 登记页面 ↗'};
  }
  try {
    const url = new URL(paper.url);
    if (!['https:', 'http:'].includes(url.protocol)) return null;
    const host = url.hostname.toLowerCase();
    if (['arxiv.org', 'export.arxiv.org'].includes(host)) {
      const id = url.pathname.replace(/^\/(?:pdf|abs)\//, '').replace(/\.pdf$/, '');
      return {url: 'https://arxiv.org/abs/' + id, label: '打开 arXiv 预印本 ↗'};
    }
    if (host === 'proceedings.mlr.press') {
      const path = url.pathname.replace(/\.pdf$/, '').split('/').filter(Boolean).slice(0, 2).join('/').replace(/\.html$/, '');
      return {url: 'https://proceedings.mlr.press/' + path + '.html', label: '打开会议论文页 ↗'};
    }
    if (['papers.nips.cc', 'papers.neurips.cc', 'proceedings.neurips.cc'].includes(host)) {
      const match = url.pathname.match(/\/paper(?:_files\/paper)?\/(\d+)\/file\/([a-f0-9]+)-Paper\.pdf/);
      return {url: match ? `https://proceedings.neurips.cc/paper/${match[1]}/hash/${match[2]}-Abstract.html` : url.href,
        label: '打开会议论文页 ↗'};
    }
    if (host === 'jmlr.org' || host === 'www.jmlr.org') {
      const match = url.pathname.match(/\/papers\/volume(\d+)\/([^/]+)\//);
      return {url: match ? `https://jmlr.org/papers/v${match[1]}/${match[2]}.html` : url.href, label: '打开期刊官网 ↗'};
    }
    if (host === 'hal.science' || host.startsWith('eprints.')) return {url: url.href, label: '打开机构仓储 ↗'};
    if (host === 'ci.nii.ac.jp' || host === 'cir.nii.ac.jp') return {url: url.href, label: '打开 NII 学术索引 ↗'};
    if (host.endsWith('.edu')) return {url: url.href, label: '打开高校存档 ↗'};
    return {url: url.href, label: '打开来源页面 ↗'};
  } catch { return null; }
}
