#!/usr/bin/env python3
"""Generate the counts and real examples shown on the core ontology page.

Run from anywhere: python3 scripts/build_ontology_graph.py
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'static/ontology-graph-data.js'
CODE = re.compile(r'(?<![A-Za-z0-9.,])\d{4}(?![A-Za-z0-9])|(?<![A-Z0-9])E(?:B[A-Z0-9]{1,3}|(?!25\b|28\b|10\b|20\b)[0-9][A-Z0-9]{1,3})(?![A-Za-z0-9])')


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def strategies():
    folder = ROOT / 'knowledge/long_tail'
    written = sum(len(re.findall(r'^## long-tail-', (folder / name).read_text(encoding='utf-8'), re.M)) for name in ('长尾场景策略库.md', '评测修复策略库.md'))
    return written + sum(len(load('knowledge/long_tail/' + name)) for name in ('长尾问题_检索策略.json', '双语补充_检索策略.json', '多模态_检索策略.json'))


NAMES = {'T2080': 'S1 Pro 扫地机', 'T8D04': 'S1 Pro 吸奶器', 'T2351': 'X10 Pro Omni', 'T2352': 'Omni E28', 'T2353': 'Omni E25',
         'T2280': 'Omni C20', 'T2292': 'C10', 'T8170': 'SoloCam S340', 'T2071': 'eufy RoboVac'}
FAQ_ROWS = None


def faq_rows():
    global FAQ_ROWS
    if FAQ_ROWS is None:
        FAQ_ROWS = {('r' if 'Robovacs' in ref['file'] else 'b') + '-' + str(ref['row']) for entry in load('data/faq-cache.json')['entries'] for ref in entry['sources']}
    return FAQ_ROWS


def core_sample(pn, knowledge, tickets, size=5):
    """A fixed, deterministic sample for one product: the same product always gives the same graph."""
    rows = [r for r in knowledge if pn in re.findall(r'[A-Z][A-Z0-9]{4}', r['PN'])]
    entries = []
    for row in rows:
        ident = ('r' if 'Robovacs' in row['source_file'] else 'b') + '-' + str(row['source_row'])
        codes = CODE.findall(row['Title']) if re.search(r'error|code|alert|错误|故障', row['Title'], re.I) else []
        codes = [c for c in codes if not re.fullmatch(r'(?:19|20)\d\d', c)]
        entries.append((ident, row, codes[0] if codes else None))
    entries.sort(key=lambda e: int(e[1]['source_row']))
    own = [t for t in tickets if str(t.get('SKU', ''))[:5] == pn]
    said = lambda code: any(re.search(r'(?<![A-Za-z0-9])' + code + r'(?![A-Za-z0-9])', t['客户首封邮件内容']) for t in own)
    chosen, used = [], set()
    # Up to two entries reached through an error code, preferring codes customers actually reported.
    for ident, row, code in sorted(entries, key=lambda e: not (e[2] and said(e[2]))):
        if code and code not in used and len(used) < 2:
            used.add(code); chosen.append((ident, row, code))
    for ident, row, code in entries:  # Then reviewed FAQ entries, then the rest in source order.
        if len(chosen) < size and ident in faq_rows() and all(ident != c[0] for c in chosen):
            chosen.append((ident, row, None))
    for ident, row, code in entries:
        if len(chosen) < size and all(ident != c[0] for c in chosen):
            chosen.append((ident, row, None))
    items = []
    for ident, row, code in chosen[:size]:
        digest = hashlib.sha256((row['Title'] + '\n' + row['Content']).encode()).hexdigest()[:10]
        items.append({'id': ident, 'title': row['Title'].strip(), 'excerpt': re.sub(r'\s+', ' ', row['Content'])[:220], 'pns': row['PN'].replace(';', '、'),
                      'file': row['source_file'], 'row': row['source_row'], 'hash': digest, 'code': code})
    codes = [i['code'] for i in items if i['code']]
    ticket = next((t for t in own for c in codes if re.search(r'(?<![A-Za-z0-9])' + c + r'(?![A-Za-z0-9])', t['客户首封邮件内容'])), None) or (own[0] if own else None)
    if ticket:
        mentioned = next((c for c in codes if re.search(r'(?<![A-Za-z0-9])' + c + r'(?![A-Za-z0-9])', ticket['客户首封邮件内容'])), None)
        ticket = {'row': int(ticket['原文行号']), 'label': '工单 #' + str(ticket['原文行号']), 'sku': ticket['SKU'], 'code': mentioned, 'scenario': ticket['咨询场景']}
    return {'product': pn, 'name': NAMES.get(pn, pn), 'total': len(rows), 'items': items, 'ticket': ticket}


def main():
    source = load('data/source.json')
    sheets = source['sheets']
    tickets = sheets['客诉工单信息']['记录']
    lines = sheets['订单信息']['记录']
    knowledge = [r for r in load('data/qa-workbooks.json') if r['Status'] == 'Published' and r['Consumer Visible'] == 'Visible']
    products = {pn for r in knowledge for pn in re.findall(r'[A-Z][A-Z0-9]{4}', r['PN'])}
    codes = {c for r in knowledge if re.search(r'error|code|alert|错误|故障', r['Title'], re.I) for c in CODE.findall(r['Title'])
             if not re.fullmatch(r'(?:19|20)\d\d', c)}
    orders = {r['订单号'] for r in lines if r.get('订单号')}
    item = next(r for r in knowledge if re.search(r'(?<!\d)3212(?!\d)', r['Title']))
    ticket = next(t for t in tickets if str(t['原文行号']) == '19')
    assert '3212' in ticket['客户首封邮件内容'] and 'T2352' in item['PN']
    data = {
        'counts': {'ticket': len(tickets), 'order': len(orders), 'line': len(lines), 'product': len(products),
                   'knowledge': len(knowledge), 'code': len(codes), 'dealer': len(sheets['经销商信息']['记录']),
                   'line_of_products': len({r['First degree directory'] for r in knowledge}), 'scenario': len({t['咨询场景'] for t in tickets}),
                   'strategy': strategies()},
        'chain': source['relations']['edges'][3]['实测'],
        'example': {'title': item['Title'][:90], 'row': item['source_row'], 'pn': item['PN'], 'ticket': f"工单 #19 · {ticket['产品名']} · {ticket['SKU']}"},
    }
    data['cores'] = {pn: core_sample(pn, knowledge, tickets) for pn in sorted(products)}
    data['default'] = 'T2352'
    assert data['cores']['T2352']['items'] and all(c['items'] for c in data['cores'].values())
    OUT.write_text('window.ONTOLOGY_DATA=' + json.dumps(data, ensure_ascii=False) + ';\n', encoding='utf-8')
    print({pn: (len(c['items']), [i['code'] for i in c['items']], (c['ticket'] or {}).get('label'), (c['ticket'] or {}).get('code')) for pn, c in data['cores'].items()})
    print(OUT.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
