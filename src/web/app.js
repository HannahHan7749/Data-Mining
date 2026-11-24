const saved = window.SEARCH_DATA;
const serving = location.protocol.startsWith("http");
const $ = (x) => document.getElementById(x);
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const safe = (x) => (/^https?:\/\//i.test(x || "") ? esc(x) : "");
$("examples").innerHTML = saved
  .map((x, i) => `<option value="${i}">${esc(x.query)}</option>`)
  .join("");
// Build one paper card. Escape API text before inserting it into HTML.
function paper(p, index, enhanced) {
  const title = safe(p.url)
    ? `<a target="_blank" rel="noopener" href="${safe(p.url)}">${esc(p.title)}</a>`
    : esc(p.title);
  const authors = esc((p.authors || []).slice(0, 4).join(" / "));
  const abstract =
    typeof p.abstract === "string" ? p.abstract : JSON.stringify(p.abstract);
  const hits = (p.hits || [])
    .map(
      (hit) => `
    <div>查询 ${esc(hit.query)} · 原排名 ${hit.rank} · 权重 ${hit.weight}</div>
  `,
    )
    .join("");
  const badge =
    enhanced && p.new_vs_equal_budget
      ? '<span class="tag">原词多页结果中未出现</span>'
      : "";
  const explanation = enhanced
    ? `
    <details>
      <summary>为何进入结果？融合分数 ${p.score.toFixed(5)}</summary>
      ${hits}
    </details>
  `
    : "";
  return `
    <article class="card">
      <span class="muted">${index + 1} · ${esc(p.year || "年份未提供")}</span>
      <div><strong>${title}</strong></div>
      <div class="muted">${authors}</div>
      ${badge}${explanation}
      <details>
        <summary>摘要与记录标识</summary>
        <p>${esc(abstract) || "接口未提供摘要"}</p>
        <p>${esc(p.doi || p.id || p.key)}</p>
      </details>
    </article>
  `;
}

// Each expansion retains its source triples and CSV line numbers.
function evidenceMarkup(expansions) {
  return expansions
    .map((expansion) => {
      const lines = expansion.evidence
        .map(
          (edge) =>
            `行 ${edge.source_line}: ${edge.subject} — ${edge.relation} → ${edge.object}`,
        )
        .join("\n");
      return `<strong>${esc(expansion.term)}</strong><pre>${esc(lines)}</pre>`;
    })
    .join("");
}

// Render both methods from the same search response.
function show(result) {
  $("query").value = result.query;
  const metrics = result.metrics;
  const plan = result.plan;
  const expansions = plan.expansions;
  const normalization = plan.normalization
    ? `输入缩写 ${esc(result.query)} 已转换为 ${esc(result.search_query)}；两侧均使用完整名称检索。`
    : "";
  const aliases =
    (plan.aliases || [])
      .map((alias) => {
        const suffix =
          alias.kind === "derived input abbreviation"
            ? "（从图谱标签提取的缩写）"
            : "";
        return `
      <span class="tag" title="${esc(alias.source_uri)}">
        ${esc(alias.term)}${suffix}
      </span>
    `;
      })
      .join("") || "未匹配到图谱概念";
  const graph = expansions.length
    ? expansions
        .map((expansion) => {
          const relation =
            expansion.relation === "superTopicOf" ? "下位主题" : "等价概念组";
          return `<span class="tag">${esc(expansion.term)} · ${relation}</span>`;
        })
        .join("")
    : esc(plan.no_expansion_reason || "没有可用扩展，保留原始查询");
  const excluded = esc(
    plan.excluded
      .map((item) => item.term + " (" + item.reason + ")")
      .join("; "),
  );
  const errors = result.errors.length
    ? `<p class="error">部分请求失败：${esc(JSON.stringify(result.errors))}</p>`
    : "";
  const enhancedTitle = expansions.length
    ? "图谱扩展 + 融合排序"
    : "原词结果（本次未增强）";
  const enhancedCards =
    result.enhanced.map((p, i) => paper(p, i, true)).join("") ||
    "<p>暂无结果</p>";

  $("out").innerHTML = `
    <section class="panel">
      <h2>本次使用的图谱关系</h2>
      <p class="muted">${normalization}</p>
      <p>等价名称与输入别名：${aliases}</p>
      <div id="graph">
        <span class="tag">${esc(result.query)}</span><span>→</span>${graph}
      </div>
      <details>
        <summary>查看关系出处与未采用的概念</summary>
        <p>CSO 原始 CSV 行号；原始关系方向保留。等价概念组可能通过多条关系连通。</p>
        ${evidenceMarkup(expansions)}
        <p>未采用：${excluded}</p>
      </details>
    </section>
    <section class="panel">
      <span class="metric">增强结果 <b>${metrics.enhanced_unique}</b> 篇</span>
      <span class="metric">原词多页检索 <b>${metrics.equal_budget_unique}</b> 篇</span>
      <p class="muted">
        左侧按原顺序合并原关键词第 1–${metrics.planned_requests_per_method} 页；
        右侧合并原词和图谱扩展词的结果。
        两种方法各计划 ${metrics.planned_requests_per_method} 次请求，每次最多 10 篇。
        篇数变化不等于相关性或召回率提升。
      </p>
      ${errors}
    </section>
    <div class="grid">
      <section><h2>Acemap 原词多页检索</h2><div id="left"></div></section>
      <section><h2>${enhancedTitle}</h2>${enhancedCards}</section>
    </div>
    <details>
      <summary>复现所用响应文件</summary>
      <pre>${esc(result.sources.join("\n"))}</pre>
    </details>
  `;
  $("left").innerHTML =
    result.equal_budget.map((p, i) => paper(p, i, false)).join("") ||
    "<p>暂无结果</p>";
}

$("examples").onchange = () => show(saved[Number($("examples").value)]);
$("notice").textContent = serving
  ? "在线模式会读取 Acemap；离线模式仅使用已保存响应。"
  : "这是可双击打开的离线展示。可以切换已有示例；检索新词请按 README 启动本地程序。";
$("go").onclick = async () => {
  const q = $("query").value.trim();
  if (!serving) {
    const r = saved.find(
      (x) =>
        x.query.toLowerCase() === q.toLowerCase() ||
        (x.plan.aliases || []).some(
          (a) =>
            a.term.toLowerCase() === q.toLowerCase() &&
            a.kind === "derived input abbreviation",
        ),
    );
    if (r) show(r);
    else
      $("notice").textContent =
        "该关键词未保存在展示中，请选择已有示例或启动本地程序。";
    return;
  }
  $("go").disabled = true;
  $("notice").textContent = "正在检索…";
  try {
    const response = await fetch(
      "/search?" + new URLSearchParams({ q, mode: $("mode").value }),
    );
    const r = await response.json();
    if (!response.ok) throw Error(r.error);
    show(r);
    $("notice").textContent = "检索完成";
  } catch (e) {
    $("notice").textContent = e.message;
  } finally {
    $("go").disabled = false;
  }
};
if (saved.length) show(saved[0]);
