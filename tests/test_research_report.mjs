import assert from 'node:assert/strict';

class Node {
  constructor(tag, text = '') { this.tag = tag; this.textContent = text; this.children = []; this.listeners = {}; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = [...items]; }
  addEventListener(event, callback) { this.listeners[event] = callback; }
  setAttribute() {}
}
globalThis.document = {
  createElement: tag => new Node(tag),
  createTextNode: text => new Node('#text', text),
};

const {renderResearchText} = await import('../frontend/components/research-report.js');
const root = new Node('div');
let cited = 0;
renderResearchText(root, '## 主要方法\n\n**偏差控制。** Maxmin Q-learning [1]\n\n- 方法 A [2]\n\n<script>alert(1)</script>', number => { cited = number; });
assert.equal(root.children[0].tag, 'h3');
assert.equal(root.children[1].tag, 'p');
assert.equal(root.children[1].children[0].tag, 'strong');
const citation = root.children[1].children.find(item => item.tag === 'button');
assert.equal(citation.textContent, '[1]');
citation.listeners.click();
assert.equal(cited, 1);
assert.equal(root.children[2].tag, 'ul');
assert.equal(root.children[3].tag, 'p');
assert.equal(root.children[3].children[0].tag, '#text');
assert.equal(root.children[3].children[0].textContent, '<script>alert(1)</script>');
const numbered = new Node('div');
renderResearchText(numbered, '1. First [1]\n\n2. Second [2]\n\n3. Third [1]', () => {});
assert.equal(numbered.children.length, 1);
assert.equal(numbered.children[0].tag, 'ol');
assert.equal(numbered.children[0].children.length, 3);
assert.equal(numbered.children[0].start, 1);
console.log('Research report renderer: headings, emphasis, citations, continuous lists, and text safety passed.');
