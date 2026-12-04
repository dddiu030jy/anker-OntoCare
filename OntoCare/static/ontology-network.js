/* Dependency-free SVG network: force layout, stable positions between updates, focus and hover. */
(function (root) {
  'use strict';
  const NS = 'http://www.w3.org/2000/svg';
  const CLASSES = {
    Utterance: { name: '用户这句话', en: 'Utterance', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b', strong: true },
    Reply: { name: '答复', en: 'Reply', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b', strong: true },
    Ticket: { name: '工单', en: 'Ticket', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Scenario: { name: '咨询场景', en: 'Scenario', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Intent: { name: '诉求', en: 'Intent', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Topic: { name: '问题类型', en: 'Problem', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Alias: { name: '产品别名', en: 'Alias', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    ProductLine: { name: '产品线', en: 'Product line', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Product: { name: '产品 PN', en: 'Product', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b', strong: true },
    Order: { name: '订单', en: 'Order', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    OrderLine: { name: '订单明细', en: 'Line item', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Logistics: { name: '物流记录', en: 'Shipment', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    ErrorCode: { name: '错误码', en: 'Error code', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    KnowledgeItem: { name: '知识条目', en: 'Knowledge', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    ReviewStrategy: { name: '核查策略', en: 'Review strategy', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Dealer: { name: '经销商', en: 'Dealer', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Media: { name: '图片 / 视频', en: 'Media', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    Case: { name: '服务案件', en: 'Service case', group: 'term', shape: 'round', fill: '#eef1fd', stroke: '#aab4ea', text: '#27306b' },
    State: { name: '案件状态', en: 'State', group: 'constraint', shape: 'hex', fill: '#fdf3e3', stroke: '#efc98e', text: '#8a6320' },
    Rule: { name: '决策规则', en: 'Decision rule', group: 'constraint', shape: 'hex', fill: '#fdf3e3', stroke: '#efc98e', text: '#8a6320', strong: true },
    Constraint: { name: '适用约束', en: 'Constraint', group: 'constraint', shape: 'hex', fill: '#fdf3e3', stroke: '#efc98e', text: '#8a6320' },
    Allowed: { name: '允许动作', en: 'Allowed', group: 'constraint', shape: 'hex', fill: '#fdf3e3', stroke: '#efc98e', text: '#8a6320' },
    Forbidden: { name: '禁止动作', en: 'Blocked', group: 'constraint', shape: 'hex', fill: '#fdf3e3', stroke: '#efc98e', text: '#8a6320' },
    Human: { name: '人工复核', en: 'Human review', group: 'constraint', shape: 'hex', fill: '#fdf3e3', stroke: '#efc98e', text: '#8a6320' },
    Evidence: { name: '证据', en: 'Evidence', group: 'evidence', shape: 'ellipse', fill: '#f1edfc', stroke: '#c5b6ec', text: '#4f3a96' },
    Mapping: { name: '字段映射', en: 'Field mapping', group: 'mapping', shape: 'rect', fill: '#eaf8f1', stroke: '#a5dcc0', text: '#1d6b49' },
  };
  const GROUPS = { term: ['业务概念', 'Business terms'], constraint: ['使用约束', 'Constraints'], evidence: ['证据', 'Evidence'], mapping: ['数据落地', 'Data mapping'] };
  const FONT = '-apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans SC",Arial,sans-serif';
  const measure = typeof document !== 'undefined' ? document.createElement('canvas').getContext('2d') : null;

  function make(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
    if (parent) parent.append(e);
    return e;
  }
  function wrap(text, width, lines, font) {
    measure.font = font;
    const parts = String(text).match(/[⺀-鿿＀-￯]|[^\s⺀-鿿＀-￯]+|\s+/g) || [''];
    const out = []; let line = '';
    for (const part of parts) {
      if (measure.measureText(line + part).width <= width) { line += part; continue; }
      if (line.trim()) out.push(line.trim());
      line = part.trim() ? part : '';
      if (out.length >= lines) break;
    }
    if (out.length < lines && line.trim()) out.push(line.trim());
    else if (line.trim() && out.length >= lines) out[lines - 1] = out[lines - 1].slice(0, -1) + '…';
    return out.slice(0, lines);
  }
  function hash(text) { let h = 7; for (const c of String(text)) h = (h * 31 + c.codePointAt(0)) >>> 0; return h; }

  function create(container, options) {
    const opts = Object.assign({ minWidth: 380, labelSize: 11, maxWidth: 118, lines: 2, spring: 92, charge: 1500 }, options);
    const svg = make('svg', { class: 'onet', role: 'img', 'aria-label': opts.label || '本体关系网' });
    container.replaceChildren(svg);
    const edgeLayer = make('g', {}, svg), labelLayer = make('g', {}, svg), nodeLayer = make('g', {}, svg);
    const positions = new Map();
    let nodes = [], edges = [], state = { focus: null, hot: null, selected: null };

    function size(n) {
      const style = CLASSES[n.cls] || CLASSES.KnowledgeItem;
      n.font = (style.strong ? '700 ' : '600 ') + opts.labelSize + 'px ' + FONT;
      n.lines = wrap(n.label, opts.maxWidth, n.sub ? 1 : opts.lines, n.font);
      measure.font = n.font;
      const text = Math.max(...n.lines.map(l => measure.measureText(l).width), n.sub ? measure.measureText(n.sub).width * 0.92 : 0);
      const pad = style.shape === 'hex' ? 30 : style.shape === 'ellipse' ? 28 : 18;
      n.w = Math.max(text + pad, 44);
      n.h = n.lines.length * opts.labelSize * 1.3 + (n.sub ? opts.labelSize * 1.25 : 0) + (style.shape === 'ellipse' ? 16 : 13);
    }
    function radial() {
      // Spread a breadth-first tree from the hub: each branch gets an angle proportional to its leaves.
      const hub = nodes.find(n => n.hub) || nodes[0];
      const adjacent = new Map(nodes.map(n => [n.id, []]));
      edges.forEach(e => { if (adjacent.has(e.from) && adjacent.has(e.to)) { adjacent.get(e.from).push(e.to); adjacent.get(e.to).push(e.from); } });
      const byId = new Map(nodes.map(n => [n.id, n])), children = new Map(), depth = new Map([[hub.id, 0]]), queue = [hub.id];
      while (queue.length) {
        const id = queue.shift();
        children.set(id, []);
        adjacent.get(id).forEach(next => { if (!depth.has(next)) { depth.set(next, depth.get(id) + 1); children.get(id).push(next); queue.push(next); } });
      }
      nodes.forEach(n => { if (!depth.has(n.id)) { depth.set(n.id, 1); children.set(n.id, []); children.get(hub.id).push(n.id); } });
      // Two rings keep it readable in a narrow panel: what the sentence touches directly, then the rest.
      const order = [];
      const walk = id => { order.push(id); children.get(id).forEach(walk); };
      walk(hub.id);
      hub.x = 0; hub.y = 0;
      [1, 2].forEach(ring => {
        const members = order.filter(id => id !== hub.id && Math.min(depth.get(id), 2) === ring);
        members.forEach((id, i) => {
          const angle = -Math.PI / 2 + (ring === 2 ? Math.PI / Math.max(members.length, 1) : 0) + i * 2 * Math.PI / members.length;
          const scale = ring === 1 ? 1 : 1.85;
          byId.get(id).x = Math.cos(angle) * opts.ringX * scale;
          byId.get(id).y = Math.sin(angle) * opts.ringY * scale;
        });
      });
      for (let t = 0; t < 60; t++) {
        for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
          const a = nodes[i], b = nodes[j], dx = a.x - b.x, dy = a.y - b.y, rx = (a.w + b.w) / 2 + 8, ry = (a.h + b.h) / 2 + 8;
          if (Math.abs(dx) >= rx || Math.abs(dy) >= ry) continue;
          const ox = rx - Math.abs(dx), oy = ry - Math.abs(dy), ma = a.hub ? 0 : b.hub ? 1 : 0.5, mb = b.hub ? 0 : a.hub ? 1 : 0.5;
          if (ox < oy) { const s = Math.sign(dx || 1) * ox; a.x += s * ma; b.x -= s * mb; } else { const s = Math.sign(dy || 1) * oy; a.y += s * ma; b.y -= s * mb; }
        }
      }
    }
    function layout(fresh) {
      if (opts.ringX) { radial(); return; }
      const byId = new Map(nodes.map(n => [n.id, n]));
      const links = edges.filter(e => byId.has(e.from) && byId.has(e.to));
      nodes.forEach(n => {
        if (n.hub) { n.x = 0; n.y = 0; return; }
        const known = positions.get(n.id);
        if (known) { n.x = known.x; n.y = known.y; return; }
        const anchor = links.map(e => (e.from === n.id ? e.to : e.to === n.id ? e.from : null)).map(id => positions.get(id)).find(Boolean);
        const h = hash(n.id), angle = (h % 360) * Math.PI / 180, radius = 70 + (h % 60);
        const base = anchor || n.seed || { x: 0, y: 0 };
        n.x = base.x + Math.cos(angle) * radius; n.y = base.y + Math.sin(angle) * radius;
      });
      let alpha = fresh ? 1 : 0.5;
      const iterations = fresh ? 340 : 170;
      for (let t = 0; t < iterations; t++) {
        nodes.forEach(n => { n.fx = 0; n.fy = 0; });
        for (let i = 0; i < nodes.length; i++) {
          const a = nodes[i];
          for (let j = i + 1; j < nodes.length; j++) {
            const b = nodes[j];
            let dx = a.x - b.x, dy = a.y - b.y;
            if (!dx && !dy) { dx = 1; dy = 0.5; }
            const d2 = Math.max(dx * dx + dy * dy, 90), f = opts.charge * alpha / d2, d = Math.sqrt(d2);
            a.fx += dx / d * f; a.fy += dy / d * f; b.fx -= dx / d * f; b.fy -= dy / d * f;
            const rx = (a.w + b.w) / 2 + 10, ry = (a.h + b.h) / 2 + 12;
            if (Math.abs(dx) < rx && Math.abs(dy) < ry) {
              const ox = rx - Math.abs(dx), oy = ry - Math.abs(dy), ma = a.hub ? 0 : b.hub ? 2 : 1, mb = b.hub ? 0 : a.hub ? 2 : 1;
              if (ox < oy) { const s = Math.sign(dx || 1) * ox * 0.28; a.x += s * ma; b.x -= s * mb; } else { const s = Math.sign(dy || 1) * oy * 0.28; a.y += s * ma; b.y -= s * mb; }
            }
          }
        }
        links.forEach(e => {
          const a = byId.get(e.from), b = byId.get(e.to), dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
          const rest = opts.spring + (a.w + b.w) / 4, f = (d - rest) * 0.06 * alpha;
          a.fx += dx / d * f; a.fy += dy / d * f; b.fx -= dx / d * f; b.fy -= dy / d * f;
        });
        nodes.forEach(n => {
          const pull = 0.016 * alpha, home = n.seed || { x: 0, y: 0 }, weight = n.seed ? 2.2 : 1;
          n.fx += (home.x - n.x) * pull * weight; n.fy += (home.y - n.y) * pull * weight;
          if (n.hub) return;
          n.x += Math.max(-14, Math.min(14, n.fx)); n.y += Math.max(-14, Math.min(14, n.fy));
        });
        alpha *= 0.992;
      }
      nodes.forEach(n => positions.set(n.id, { x: n.x, y: n.y }));
    }
    function fit() {
      if (!nodes.length) return;
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      nodes.forEach(n => { x0 = Math.min(x0, n.x - n.w / 2); y0 = Math.min(y0, n.y - n.h / 2); x1 = Math.max(x1, n.x + n.w / 2); y1 = Math.max(y1, n.y + n.h / 2); });
      const box = container.getBoundingClientRect();
      const ratio = (box.width || 400) / (box.height || 400);
      let w = Math.max(x1 - x0 + 34, opts.minWidth), h = y1 - y0 + 34;
      if (w / h < ratio) w = h * ratio; else h = w / ratio;
      svg.setAttribute('viewBox', [(x0 + x1 - w) / 2, (y0 + y1 - h) / 2, w, h].join(' '));
    }
    function ends(a, b) {
      const dx = b.x - a.x, dy = b.y - a.y;
      const reach = (n, sx, sy) => {
        const scale = Math.min(sx ? (n.w / 2 + 3) / Math.abs(sx) : Infinity, sy ? (n.h / 2 + 3) / Math.abs(sy) : Infinity);
        return Math.min(scale, 0.49);
      };
      const s = reach(a, dx, dy), t = reach(b, dx, dy);
      return [a.x + dx * s, a.y + dy * s, b.x - dx * t, b.y - dy * t];
    }
    function paint() {
      const byId = new Map(nodes.map(n => [n.id, n]));
      nodes.forEach(n => n.g && n.g.setAttribute('transform', `translate(${n.x} ${n.y})`));
      edges.forEach(e => {
        const a = byId.get(e.from), b = byId.get(e.to);
        if (!a || !b || !e.line) return;
        const [x1, y1, x2, y2] = ends(a, b);
        e.line.setAttribute('x1', x1); e.line.setAttribute('y1', y1); e.line.setAttribute('x2', x2); e.line.setAttribute('y2', y2);
        e.tag.setAttribute('x', (x1 + x2) / 2); e.tag.setAttribute('y', (y1 + y2) / 2 + 3);
      });
    }
    function shape(g, n, style) {
      const w = n.w, h = n.h;
      if (style.shape === 'hex') {
        const hw = w / 2, hh = h / 2, tip = Math.min(13, hw * 0.4);
        return make('polygon', { class: 'onet-shape', points: [[-hw, 0], [-hw + tip, -hh], [hw - tip, -hh], [hw, 0], [hw - tip, hh], [-hw + tip, hh]].map(p => p.join(',')).join(' ') }, g);
      }
      if (style.shape === 'ellipse') return make('ellipse', { class: 'onet-shape', rx: w / 2, ry: h / 2 }, g);
      return make('rect', { class: 'onet-shape', x: -w / 2, y: -h / 2, width: w, height: h, rx: style.shape === 'pill' ? h / 2 : style.shape === 'rect' ? 3 : 8 }, g);
    }
    function draw() {
      edgeLayer.replaceChildren(); labelLayer.replaceChildren(); nodeLayer.replaceChildren();
      const now = new Set(nodes.map(n => n.id));
      edges = edges.filter(e => now.has(e.from) && now.has(e.to));
      edges.forEach(e => {
        e.line = make('line', { class: 'onet-edge' + (e.dotted ? ' dotted' : '') }, edgeLayer);
        e.tag = make('text', { class: 'onet-tag', 'text-anchor': 'middle' }, labelLayer);
        e.tag.textContent = e.rel || '';
      });
      nodes.forEach(n => {
        const style = CLASSES[n.cls] || CLASSES.KnowledgeItem;
        const g = make('g', { class: 'onet-node' + (n.isNew ? ' fresh' : ''), tabindex: 0, role: 'button', 'aria-label': (style.name + '：' + n.label) }, nodeLayer);
        n.g = g;
        const body = shape(g, n, style);
        body.style.fill = style.fill; body.style.stroke = style.stroke;
        const lh = opts.labelSize * 1.3, block = n.lines.length * lh + (n.sub ? opts.labelSize * 1.25 : 0);
        n.lines.forEach((line, i) => {
          const t = make('text', { y: -block / 2 + lh * (i + 0.72), 'text-anchor': 'middle', class: 'onet-label' }, g);
          t.style.font = n.font; t.style.fill = style.text; t.textContent = line;
        });
        if (n.sub) {
          const t = make('text', { y: block / 2 - opts.labelSize * 0.32, 'text-anchor': 'middle', class: 'onet-sub' }, g);
          t.style.fontSize = (opts.labelSize * 0.92) + 'px'; t.style.fill = style.text; t.textContent = n.sub;
        }
        attach(n, g);
      });
    }
    function attach(n, g) {
      let start = null;
      g.addEventListener('pointerdown', ev => { start = { x: ev.clientX, y: ev.clientY, moved: false }; g.setPointerCapture(ev.pointerId); ev.stopPropagation(); });
      g.addEventListener('pointermove', ev => {
        if (!start) return;
        const matrix = svg.getScreenCTM(); if (!matrix) return;
        const dx = (ev.clientX - start.x) / matrix.a, dy = (ev.clientY - start.y) / matrix.d;
        if (Math.hypot(ev.clientX - start.x, ev.clientY - start.y) < 4 && !start.moved) return;
        start.moved = true; n.x += dx; n.y += dy; start.x = ev.clientX; start.y = ev.clientY;
        positions.set(n.id, { x: n.x, y: n.y }); paint();
      });
      g.addEventListener('pointerup', () => { if (start && !start.moved && opts.onSelect) opts.onSelect(n); start = null; });
      g.addEventListener('pointercancel', () => { start = null; });
      g.addEventListener('keydown', ev => { if ((ev.key === 'Enter' || ev.key === ' ') && opts.onSelect) { ev.preventDefault(); opts.onSelect(n); } });
      g.addEventListener('pointerenter', ev => { if (ev.pointerType === 'mouse') hover(n.id); });
      g.addEventListener('pointerleave', ev => { if (ev.pointerType === 'mouse') hover(null); });
    }
    function hover(id) {
      const near = new Set(id ? [id] : []);
      if (id) edges.forEach(e => { if (e.from === id) near.add(e.to); if (e.to === id) near.add(e.from); });
      style(near, id);
    }
    function style(near, hoverId) {
      const focus = near && near.size ? near : state.focus;
      nodes.forEach(n => {
        if (!n.g) return;
        n.g.classList.toggle('dim', !!(focus && !focus.has(n.id)));
        n.g.classList.toggle('on', state.selected === n.id);
      });
      edges.forEach(e => {
        if (!e.line) return;
        const inFocus = focus ? focus.has(e.from) && focus.has(e.to) && (!hoverId || e.from === hoverId || e.to === hoverId) : false;
        const hot = hoverId ? inFocus : !!(state.hot && state.hot.has(e.from + '|' + e.to));
        e.line.classList.toggle('dim', !!(focus && !inFocus));
        e.line.classList.toggle('hot', hot);
        e.tag.classList.toggle('show', !!(hot && (hoverId || opts.alwaysTag)));
      });
    }
    return {
      update(nextNodes, nextEdges, view) {
        const known = new Set(nodes.map(n => n.id));
        const fresh = !nodes.length;
        const old = new Map(nodes.map(n => [n.id, n]));
        nodes = nextNodes.map(n => Object.assign({}, n, { isNew: !known.has(n.id) && !fresh }));
        nodes.forEach(n => { size(n); const o = old.get(n.id); if (o) { n.x = o.x; n.y = o.y; } });
        edges = nextEdges.map(e => Object.assign({}, e));
        const changed = fresh || nodes.length !== old.size || nodes.some(n => !known.has(n.id));
        if (changed) layout(fresh);
        draw(); paint(); fit();
        this.focus(view || {});
      },
      focus(view) {
        state = Object.assign(state, view);
        style(null, null);
      },
      fit,
      clear() { nodes = []; edges = []; positions.clear(); edgeLayer.replaceChildren(); labelLayer.replaceChildren(); nodeLayer.replaceChildren(); },
    };
  }
  root.OntologyNetwork = { create, CLASSES, GROUPS };
}(typeof window === 'undefined' ? this : window));
