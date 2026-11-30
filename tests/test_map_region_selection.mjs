import assert from 'node:assert/strict';
import {buildRegionLayout, regionContainingPaper} from '../frontend/components/map-regions.js';

const papers = [
  {paper_id: 'multi', concept_ids: ['method-b']},
  {paper_id: 'unmatched', concept_ids: []},
];
const points = papers.map(paper => ({paper_id: paper.paper_id}));
const branches = [
  {id: 'method-a', label: 'Method A', papers: [papers[0]]},
  {id: 'method-b', label: 'Method B', papers: [papers[0]]},
];
const layout = buildRegionLayout(points, papers, {id: 'root', label: 'Root'}, branches);
assert.equal(layout.memberships.get('multi').length, 2, 'the paper still matches both topics');
assert.equal(regionContainingPaper(layout, 'multi')?.id, 'method-b', 'highlight its actual dot region');
assert.equal(layout.regions.filter(region => region.points.some(point => point.paper_id === 'multi')).length, 1);
assert.equal(regionContainingPaper(layout, 'unmatched')?.id, 'unmatched', 'unmatched papers still have a region');
assert.equal(regionContainingPaper(layout, 'outside'), null, 'out-of-scope papers do not highlight a region');

const leaf = buildRegionLayout(points, papers, {id: 'leaf', label: 'Leaf'}, []);
assert.equal(regionContainingPaper(leaf, 'multi')?.id, 'leaf', 'leaf topics have a visible region');
console.log('Map region selection: multi-topic, unmatched, out-of-scope, and leaf cases passed.');
