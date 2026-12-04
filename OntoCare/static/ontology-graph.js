/* Core ontology as a radial graph around one product. Entries come from scripts/build_ontology_graph.py. */
(function () {
  'use strict';
  const DATA = window.ONTOLOGY_DATA, KEY = 'ontocare_last_product';
  let core = null, origin = 'default';
  function remembered() { try { return localStorage.getItem(KEY); } catch (error) { return null; } }
  function pickProduct() {
    const fromUrl = new URLSearchParams(location.search).get('pn');
    if (fromUrl && DATA.cores[fromUrl]) return [fromUrl, 'url'];
    const last = remembered();
    if (last && DATA.cores[last]) return [last, 'chat'];
    return [DATA.default, 'default'];
  }
  const stage = document.getElementById('graph'), detail = document.getElementById('detail');
  const NS = 'http://www.w3.org/2000/svg';
  const FONT = '-apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans SC",Arial,sans-serif';
  const measure = document.createElement('canvas').getContext('2d');
  const GROUP = { term: 'Term（业务概念）', constraint: 'Constraint（使用约束）', mapping: 'Mapping（数据落地）', evidence: 'Evidence（证据）' };

  function wrap(text, width, lines, font) {
    measure.font = font;
    const parts = String(text).match(/[⺀-鿿＀-￯]|[^\s⺀-鿿＀-￯]+|\s+/g) || [''];
    const out = []; let line = '';
    for (const part of parts) {
      if (measure.measureText(line + part).width <= width) { line += part; continue; }
      if (line.trim()) out.push(line.trim());
      line = part.trim() ? part : '';
    }
    if (line.trim()) out.push(line.trim());
    if (out.length > lines) { out.length = lines; out[lines - 1] = out[lines - 1].replace(/.{0,2}$/, '') + '…'; }
    return out;
  }

  function buildGraph() {
    const nodes = new Map(), edges = [];
    const add = n => { nodes.set(n.id, n); return n; };
    const link = (a, b, dotted, rel) => edges.push({ a, b, dotted: !!dotted, rel });
    const rx = 360, ry = 195, cx = 1.25, cy = 0.82;
    add({ id: 'hub', kind: 'term', hub: true, x: 0, y: 0, label: core.product, group: 'term', title: core.product + ' · ' + core.name, text: '产品是中心。所有知识都先按 PN 限定范围，避免跨型号或同名产品串答案。' });
    const slots = [-122, -58, 0, 58, 122, 180];
    const polar = (deg, r1, r2) => [Math.cos(deg * Math.PI / 180) * r1, Math.sin(deg * Math.PI / 180) * r2];
    const fan = (id, deg, spreads, make) => spreads.forEach((spread, i) => {
      const a = deg + spread, r = spread === 0 ? 172 : 150;
      const base = nodes.get(id), [dx, dy] = polar(a, r * cx, r * cy);
      make(i, base.x + dx, base.y + dy);
    });
    core.items.forEach((item, index) => {
      const deg = slots[index], [x, y] = polar(deg, rx, ry), id = 'kb:' + item.id;
      add({ id, kind: 'term', x, y, label: item.title, group: 'term', title: item.title, text: item.excerpt, facts: [['适用 PN', item.pns], ['来源', item.file + ' 第 ' + item.row + ' 行']], source: item.id });
      link('hub', id, false, '按 PN 限定');
      if (item.code) {
        const [mx, my] = polar(deg + (deg < 0 ? -16 : 16), rx * 0.5, ry * 0.5);
        const code = add({ id: 'code:' + item.code, kind: 'term', x: mx, y: my, label: item.code, group: 'term', title: '错误码 ' + item.code, text: '连接产品和对应的排障知识。同一错误码在不同型号上要分别解释。' });
        link('hub', code.id, false, '出现'); link(code.id, id, false, '查到');
      }
      const cons = 'cons:' + item.id, map = 'map:' + item.id, ev = 'ev:' + item.id;
      fan(id, deg, [-62, 0, 62], (i, sx, sy) => {
        if (i === 0) add({ id: cons, kind: 'constraint', x: sx, y: sy, label: 'product_applicability', group: 'constraint', title: '产品适用约束', text: '这条知识只对下列 PN 生效。检索时先按 PN 过滤。', facts: [['适用 PN', item.pns]] });
        if (i === 1) add({ id: ev, kind: 'evidence', x: sx, y: sy, label: 'ev:qa-' + item.hash, group: 'evidence', title: '证据', text: '标题和正文的内容哈希，加上文件和行号，回答可以点回原文核对。', facts: [['内容哈希', item.hash], ['来源', item.file + ' 第 ' + item.row + ' 行']], source: item.id });
        if (i === 2) add({ id: map, kind: 'mapping', x: sx, y: sy, label: 'qa.title + qa.content', group: 'mapping', title: '字段映射', text: '业务概念落到源表的哪几列。', facts: [['文件', item.file], ['行号', item.row]] });
      });
      link(id, cons, false, '受约束'); link(id, map, true, '映射'); link(id, ev, true, '溯源'); link(cons, ev, true, '依据'); link(map, ev, true, '读取');
    });
    const deg = slots[5], [rxPos, ryPos] = polar(deg, rx, ry);
    add({ id: 'rule', kind: 'constraint', big: true, x: rxPos, y: ryPos, label: '决策规则', group: 'constraint', title: '决策规则', text: '由代码根据质保、渠道和排障状态确定性计算，模型不能绕过。' });
    link('hub', 'rule', false, '进入');
    fan('rule', deg, [-62, 0, 62], (i, sx, sy) => {
      if (i === 0) add({ id: 'warranty', kind: 'constraint', x: sx, y: sy, label: '质保状态', group: 'constraint', title: '质保状态', text: '按订单明细的质保结束日期和当前日期计算。未知不等于过保。' });
      if (i === 1) add({ id: 'forbidden', kind: 'constraint', x: sx, y: sy, label: '禁止：direct_refund', group: 'constraint', title: '禁止动作', text: '即使模型读到退款政策，也不能进入这个动作。' });
      if (i === 2) add({ id: 'allowed', kind: 'constraint', x: sx, y: sy, label: '允许：人工复核', group: 'constraint', title: '允许动作', text: '高风险诉求最多走到人工复核。演示系统没有真实的退款或换货执行器。' });
    });
    link('rule', 'warranty', false, '输入'); link('rule', 'forbidden', false, '禁止'); link('rule', 'allowed', false, '允许');
    if (core.ticket) {
      const spot = polar(-90, 0, ry * 0.86), t = core.ticket, mentions = t.code && nodes.has('code:' + t.code);
      add({ id: 'ticket', kind: 'term', x: spot[0], y: spot[1], label: t.label, group: 'term', title: t.label + ' · ' + t.sku, text: '用户的一次求助，SKU 前缀落到这个产品。' + (mentions ? '邮件里提到了错误码 ' + t.code + '。' : ''), facts: [['咨询场景', t.scenario]], source: 'mail-' + t.row });
      link('ticket', 'hub', false, 'SKU 前缀');
      if (mentions) link('ticket', 'code:' + t.code, false, '提到');
    }
    return { nodes: [...nodes.values()], edges };
  }

  function make(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
    if (parent) parent.append(e);
    return e;
  }
  function size(n) {
    const term = n.kind === 'term' && !n.hub && !n.id.startsWith('code:') && n.id !== 'ticket';
    n.font = (n.hub ? '700 13px ' : term ? '500 11px ' : '500 10.5px ') + FONT;
    n.lh = term ? 13.5 : 13;
    n.lines = term ? wrap(n.label, 142, 6, n.font) : [n.label];
    measure.font = n.font;
    const width = Math.max(...n.lines.map(l => measure.measureText(l).width));
    const pad = n.kind === 'constraint' ? 40 : n.kind === 'evidence' ? 34 : n.hub ? 30 : term ? 18 : 18;
    n.w = term ? Math.max(width + pad, 150) : width + pad;
    n.h = n.lines.length * n.lh + (term ? 14 : n.kind === 'evidence' ? 20 : n.hub ? 18 : n.kind === 'constraint' ? 22 : 12);
  }
  function endPoint(n, other) {
    const dx = other.x - n.x, dy = other.y - n.y;
    const scale = Math.min(dx ? (n.w / 2) / Math.abs(dx) : Infinity, dy ? (n.h / 2) / Math.abs(dy) : Infinity, 1);
    return [n.x + dx * scale, n.y + dy * scale];
  }
  function shape(g, n) {
    const w = n.w, h = n.h;
    if (n.kind === 'constraint') {
      const hw = w / 2, hh = h / 2, tip = 18;
      make('polygon', { class: 'shape', points: [[-hw, 0], [-hw + tip, -hh], [hw - tip, -hh], [hw, 0], [hw - tip, hh], [-hw + tip, hh]].map(p => p.join(',')).join(' ') }, g);
    } else if (n.kind === 'evidence') {
      make('ellipse', { class: 'shape', rx: w / 2, ry: h / 2 }, g);
    } else {
      make('rect', { class: 'shape', x: -w / 2, y: -h / 2, width: w, height: h, rx: n.kind === 'mapping' ? 3 : 5 }, g);
    }
  }

  let graph, selected = null;
  function hover(id) {
    const svg = stage.querySelector('svg');
    if (!svg) return;
    const near = new Set(id ? [id] : []);
    if (id) graph.edges.forEach(e => { if (e.a === id) near.add(e.b); if (e.b === id) near.add(e.a); });
    svg.classList.toggle('focus', !!id);
    svg.querySelectorAll('.node').forEach(g => g.classList.toggle('near', near.has(g.dataset.id)));
    svg.querySelectorAll('.link').forEach(l => l.classList.toggle('near', l.dataset.a === id || l.dataset.b === id));
  }
  function describe(n) {
    detail.replaceChildren();
    const k = document.createElement('p'); k.className = 'kicker'; k.textContent = GROUP[n.group];
    const h = document.createElement('h2'); h.textContent = n.title;
    const p = document.createElement('p'); p.textContent = n.text;
    detail.append(k, h, p);
    (n.facts || []).forEach(([name, value]) => { const f = document.createElement('p'); f.className = 'eg'; f.textContent = name + '：' + value; detail.append(f); });
    if (n.source) {
      const a = document.createElement('a'); a.href = '/api/sources/' + encodeURIComponent(n.source); a.target = '_blank'; a.rel = 'noopener'; a.textContent = '查看原文 ↗';
      detail.append(a);
    }
  }
  function overview() {
    detail.replaceChildren();
    const h = document.createElement('h2'); h.textContent = '以 ' + core.product + (core.name !== core.product ? '（' + core.name + '）' : '') + ' 为中心的核心结构';
    const p = document.createElement('p'); p.textContent = '蓝色是业务概念，橙色是使用约束，绿色是数据落地，紫色是证据。实线是语义关系，虚线是结构引用。点节点查看说明。';
    detail.append(h, p);
  }
  function render() {
    graph = buildGraph();
    graph.nodes.forEach(size);
    const byId = new Map(graph.nodes.map(n => [n.id, n]));
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    graph.nodes.forEach(n => { x0 = Math.min(x0, n.x - n.w / 2); y0 = Math.min(y0, n.y - n.h / 2); x1 = Math.max(x1, n.x + n.w / 2); y1 = Math.max(y1, n.y + n.h / 2); });
    const pad = 22;
    const svg = make('svg', { role: 'img', 'aria-label': 'OntoCare 核心本体放射图', viewBox: [x0 - pad, y0 - pad, x1 - x0 + pad * 2, y1 - y0 + pad * 2].join(' ') });
    stage.replaceChildren(svg);
    graph.edges.forEach(e => {
      const a = byId.get(e.a), b = byId.get(e.b), p = endPoint(a, b), q = endPoint(b, a);
      make('line', { class: 'link' + (e.dotted ? ' dotted' : ''), x1: p[0], y1: p[1], x2: q[0], y2: q[1], 'data-a': e.a, 'data-b': e.b }, svg);
    });
    graph.nodes.forEach(n => {
      const g = make('g', { class: 'node ' + n.kind + (n.hub ? ' hub' : '') + (n.big ? ' big' : ''), 'data-id': n.id, transform: `translate(${n.x} ${n.y})`, tabindex: 0, role: 'button', 'aria-label': n.title }, svg);
      shape(g, n);
      const block = n.lines.length * n.lh;
      n.lines.forEach((line, i) => { const t = make('text', { y: -block / 2 + n.lh * (i + 0.74), 'text-anchor': 'middle' }, g); t.style.font = n.font; t.textContent = line; });
      const choose = () => {
        selected = selected === n.id ? null : n.id;
        svg.querySelectorAll('.node').forEach(item => item.classList.toggle('on', item.dataset.id === selected));
        hover(selected);
        if (selected) describe(n); else overview();
      };
      g.addEventListener('click', choose);
      g.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); choose(); } });
      g.addEventListener('pointerenter', ev => { if (ev.pointerType === 'mouse' && !selected) hover(n.id); });
      g.addEventListener('pointerleave', ev => { if (ev.pointerType === 'mouse' && !selected) hover(null); });
    });
  }
  const select = document.getElementById('product'), note = document.getElementById('origin');
  Object.values(DATA.cores).sort((a, b) => b.total - a.total || a.product.localeCompare(b.product)).forEach(c => {
    select.append(new Option(c.product + (c.name !== c.product ? ' · ' + c.name : ''), c.product));
  });
  function show(pn, why) {
    core = DATA.cores[pn]; origin = why; selected = null;
    select.value = pn;
    note.textContent = { chat: '来自你最近在用户端确认的产品', url: '来自链接参数', default: '还没在用户端确认过产品，先展示示例', manual: '手动选择' }[why];
    render(); overview();
    // On a phone the graph keeps a readable size and scrolls sideways, starting from the centre.
    stage.scrollLeft = (stage.scrollWidth - stage.clientWidth) / 2;
  }
  select.addEventListener('change', () => show(select.value, 'manual'));
  // Follow the chat live when both pages are open.
  window.addEventListener('storage', event => {
    if (event.key === KEY && DATA.cores[event.newValue] && origin !== 'manual' && origin !== 'url') show(event.newValue, 'chat');
  });
  show(...pickProduct());
}());
