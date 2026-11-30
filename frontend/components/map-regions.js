const OTHER = 'other';
const UNMATCHED = 'unmatched';
const MAX_NAMED_REGIONS = 8;
const PREFERRED_COLORS = ['mint', 'blue', 'lilac', 'sand', 'sage', 'rose'];
const COLORS = [...PREFERRED_COLORS, 'aqua', 'peach', 'periwinkle'];
const LAND = [[33, 161], [83, 77], [192, 36], [395, 22], [707, 30], [879, 50],
  [962, 119], [980, 294], [944, 420], [826, 504], [634, 530], [370, 532],
  [198, 513], [88, 466], [30, 366], [21, 251]];

export function buildRegionLayout(points, papers, topic, branches, maxNamedRegions = MAX_NAMED_REGIONS) {
  const byPoint = new Map(points.map(point => [point.paper_id, point]));
  const memberships = new Map(papers.map(paper => [paper.paper_id, []]));
  const named = branches.filter(branch => branch.papers.length).sort((a, b) =>
    b.papers.length - a.papers.length || a.label.localeCompare(b.label, 'en') || a.id.localeCompare(b.id, 'en'));
  for (const branch of named) {
    for (const paper of branch.papers) memberships.get(paper.paper_id)?.push(branch);
  }
  const shown = named.slice(0, maxNamedRegions);
  const hidden = named.slice(maxNamedRegions);
  const hiddenIds = new Set(hidden.map(branch => branch.id));
  const regions = shown.map((branch, index) => ({id: branch.id, label: branch.label,
    color: PREFERRED_COLORS[index % PREFERRED_COLORS.length],
    branchIds: [branch.id], members: new Set(branch.papers.map(paper => paper.paper_id)), points: []}));
  if (hidden.length) regions.push({id: OTHER, label: `其他 ${hidden.length} 个子话题`, color: 'sand',
    branchIds: [...hiddenIds], members: new Set(hidden.flatMap(branch => branch.papers.map(paper => paper.paper_id))), points: []});
  const unmatched = {id: UNMATCHED, label: '未匹配子话题', color: 'neutral', branchIds: [], members: new Set(), points: []};
  const leaf = {id: topic.id, label: topic.label, color: 'mint', branchIds: [], members: new Set(), points: []};
  const byRegion = new Map(regions.map(region => [region.id, region]));

  for (const paper of papers) {
    const matches = memberships.get(paper.paper_id);
    // Prefer a direct concept hit. Keep all memberships for counts and explanation.
    const direct = matches.find(branch => paper.concept_ids?.includes(branch.id));
    const primary = direct || matches[0];
    const region = !branches.length ? leaf
      : primary ? byRegion.get(hiddenIds.has(primary.id) ? OTHER : primary.id) : unmatched;
    if (region === unmatched || region === leaf) region.members.add(paper.paper_id);
    const point = byPoint.get(paper.paper_id);
    if (point) region.points.push(point);
  }
  if (!branches.length && leaf.members.size) regions.push(leaf);
  if (unmatched.members.size) regions.push(unmatched);
  const positions = new Map();
  const seeds = regionSeeds(regions.length, topic.id);
  for (const [index, region] of regions.entries()) {
    const seed = seeds[index];
    // Clip each region against the bisectors to its neighbours. The two regions
    // on a border start from the same edge and use the same coast perturbation.
    const cell = seeds.reduce((polygon, other) => other === seed ? polygon : clipCell(polygon, seed, other), LAND);
    region.polygon = roughenEdges(cell);
    region.center = centerOf(cell);
    region.labelWidth = labelWidth(region.polygon, region.center);
    placePoints(region, positions);
  }
  colorRegions(regions);
  return {regions, positions, memberships, scopeSize: papers.length, otherId: OTHER, otherBranches: hidden,
    hasUnmatched: unmatched.members.size > 0};
}

export function regionContainingPaper(layout, paperId) {
  return layout?.regions.find(region =>
    region.points.some(point => point.paper_id === paperId)) || null;
}

function colorRegions(regions) {
  const neighbors = new Map(regions.map(region => [region, new Set()]));
  const edgeOwners = new Map();
  for (const region of regions) {
    for (const [start, end] of edges(region.polygon)) {
      if (start[0] === end[0] && start[1] === end[1]) continue;
      const key = [start.join(','), end.join(',')].sort().join('/');
      const neighbor = edgeOwners.get(key);
      if (neighbor && neighbor !== region) {
        neighbors.get(region).add(neighbor);
        neighbors.get(neighbor).add(region);
      } else {
        edgeOwners.set(key, region);
      }
    }
  }
  // Colour in reverse removal order so each region has few neighbours already coloured.
  const remaining = new Set(regions);
  const degree = new Map(regions.map(region => [region, neighbors.get(region).size]));
  const ordered = [];
  while (remaining.size) {
    const next = [...remaining].reduce((a, b) => degree.get(a) <= degree.get(b) ? a : b);
    remaining.delete(next);
    ordered.push(next);
    for (const neighbor of neighbors.get(next)) degree.set(neighbor, degree.get(neighbor) - 1);
  }
  const assigned = new Set();
  for (const region of ordered.reverse()) {
    const used = new Set([...neighbors.get(region)].filter(neighbor => assigned.has(neighbor))
      .map(neighbor => neighbor.color));
    if (used.has(region.color)) region.color = COLORS.find(color => !used.has(color));
    assigned.add(region);
  }
}

function stableRandom(value) {
  let state = 2166136261;
  for (const char of value) state = Math.imul(state ^ char.codePointAt(0), 16777619);
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

function regionSeeds(count, topicId) {
  const random = stableRandom(topicId);
  const rows = Math.max(1, Math.round(Math.sqrt(count * .62)));
  const seeds = [];
  for (let row = 0; row < rows; row++) {
    const columns = Math.ceil((count - seeds.length) / (rows - row));
    for (let column = 0; column < columns; column++) {
      seeds.push([55 + (column + .5 + (random() - .5) * .48) * 890 / columns,
        50 + (row + .5 + (random() - .5) * .64) * 444 / rows]);
    }
  }
  return seeds;
}

function clipCell(polygon, [sx, sy], [ox, oy]) {
  const dx = ox - sx, dy = oy - sy;
  const boundary = (ox * ox + oy * oy - sx * sx - sy * sy) / 2;
  const distance = ([x, y]) => x * dx + y * dy - boundary;
  const clipped = [];
  for (const [index, start] of polygon.entries()) {
    const end = polygon[(index + 1) % polygon.length];
    const a = distance(start), b = distance(end);
    if (a <= 0) clipped.push(start);
    if ((a < 0 && b > 0) || (a > 0 && b < 0)) {
      const ratio = a / (a - b);
      clipped.push(start.map((coordinate, axis) => coordinate + (end[axis] - coordinate) * ratio));
    }
  }
  return clipped;
}

function roughenEdges(cell) {
  const vertices = cell.map(vertex => vertex.map(coordinate => Math.round(coordinate * 10000) / 10000));
  return vertices.flatMap((start, index) => {
    const end = vertices[(index + 1) % vertices.length];
    const reverse = start[0] > end[0] || (start[0] === end[0] && start[1] > end[1]);
    const [a, b] = reverse ? [end, start] : [start, end];
    const dx = b[0] - a[0], dy = b[1] - a[1], length = Math.hypot(dx, dy);
    if (length < 38) return [start];
    const random = stableRandom(`${a}/${b}`);
    const bends = [.29, .52, .74].map((fraction, bend) => {
      const sign = (bend % 2 ? -1 : 1) * (random() < .36 ? -1 : 1);
      const offset = sign * Math.min(22, length * .14) * (.4 + .6 * random()) / length;
      return [a[0] + dx * fraction - dy * offset, a[1] + dy * fraction + dx * offset];
    });
    return [start, ...(reverse ? bends.reverse() : bends)];
  });
}

function centerOf(polygon) {
  let area = 0, x = 0, y = 0;
  for (const [[ax, ay], [bx, by]] of edges(polygon)) {
    const cross = ax * by - bx * ay;
    area += cross;
    x += (ax + bx) * cross;
    y += (ay + by) * cross;
  }
  return [x / (3 * area), y / (3 * area)];
}

function edges(polygon) {
  return polygon.map((point, index) => [point, polygon[(index + 1) % polygon.length]]);
}

function crossings(border, y) {
  return border.flatMap(([[ax, ay], [bx, by]]) => (ay > y) === (by > y) ? [] :
    [ax + (bx - ax) * (y - ay) / (by - ay)]).sort((a, b) => a - b);
}

function labelWidth(polygon, [x, y]) {
  const xs = crossings(edges(polygon), y);
  const left = xs.filter(value => value < x).at(-1), right = xs.find(value => value > x);
  return Math.max(42, 2 * Math.min(x - (left ?? x), (right ?? x) - x));
}

function placePoints({points, polygon, center, id}, positions) {
  if (!points.length) return;
  const border = edges(polygon), ys = polygon.map(([, y]) => y);
  const yMin = Math.min(...ys), height = Math.max(...ys) - yMin;
  const random = stableRandom(id);
  const placed = [];
  for (const point of points) {
    let best = center, spacing = -1;
    for (let attempt = 0; attempt < 45; attempt++) {
      const y = yMin + random() * height;
      const xs = crossings(border, y);
      const index = 2 * Math.floor(random() * (xs.length / 2));
      const left = xs[index] + 8, right = xs[index + 1] - 8;
      if (!(right > left)) continue;
      const x = left + random() * (right - left);
      const nearest = placed.reduce((distance, [px, py]) => Math.min(distance, (x - px) ** 2 + (y - py) ** 2), Infinity);
      if (nearest > spacing) { best = [x, y]; spacing = nearest; }
      if (nearest >= 121) break;
    }
    placed.push(best);
    positions.set(point.paper_id, best);
  }
}
