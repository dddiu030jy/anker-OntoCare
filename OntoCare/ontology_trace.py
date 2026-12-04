"""Project one conversation turn onto the ontology: what the user said, and the path it took.

This only reads what the rules and retrieval already decided. It never changes a case.
"""
import re

import qa_workflows as qa

ERROR_CODE = re.compile(r'(?<![A-Za-z0-9.,/-])(\d{4}|E[B0-9][A-Z0-9]{1,3})(?![A-Za-z0-9])')
NOT_CODES = {'E25', 'E28', 'E10', 'E20'}
INTENTS = {
    'shipping': ('物流查询', 'Shipping', r'物流|发货|包裹|快递|到货|没收到|未收到|没到|只收到|shipping|shipped|tracking|deliver|package|not received'),
    'troubleshooting': ('故障排查', 'Troubleshooting', r'故障|报错|错误码|无法|不能|不吸|充不上|坏了|error|not working|issue|problem'),
    'warranty': ('质保咨询', 'Warranty', r'保修|质保|过保|warranty'),
    'return': ('退换诉求', 'Return', r'退货|退款|换货|refund|return|replace'),
    'dealer': ('渠道核验', 'Channel', r'授权|经销商|店铺|dealer|seller|authorized'),
}
TOPICS = {
    'power': ('无法开机', 'Power'), 'charge': ('充电问题', 'Charging'), 'suction': ('吸力问题', 'Suction'), 'wifi': ('联网问题', 'Wi-Fi'),
    'offline': ('设备离线', 'Offline'), 'case_charge': ('充电盒问题', 'Charging case'), 'app_connect': ('App 连接', 'App connection'),
    'milk_leak': ('漏奶', 'Milk leak'), 'dishwasher': ('洗碗机清洗', 'Dishwasher'), 'microwave': ('微波消毒', 'Microwave'),
    'recording': ('连续录像', 'Recording'), 'usb_charge': ('USB 充电', 'USB charging'), 'solar_charge': ('太阳能充电', 'Solar charging'),
}
ACTIONS = {
    'direct_refund': ('直接退款', 'Direct refund'), 'propose_replacement': ('承诺换货', 'Promise replacement'), 'tell_expired': ('判定过保', 'Declare expired'),
    'prepare_return_review': ('整理退货审核', 'Prepare return review'), 'prepare_replacement_review': ('整理换货审核', 'Prepare replacement review'),
    'propose_paid_repair': ('核查付费维修', 'Check paid repair'), 'guide_contact_seller': ('联系购买渠道', 'Contact seller'),
    'prepare_human_handoff': ('整理人工交接', 'Prepare handoff'), 'request_proof': ('索要购买凭证', 'Request proof'),
    'ask_product': ('询问型号', 'Ask for model'), 'run_troubleshooting': ('继续排障', 'Troubleshoot'), 'search_knowledge': ('检索知识', 'Search knowledge'),
    'escalate_human': ('转人工', 'Escalate'), 'ask_country': ('询问国家', 'Ask country'), 'ask_seller': ('询问渠道', 'Ask seller'),
}
ALLOWED_PRIORITY = ['prepare_replacement_review', 'prepare_return_review', 'propose_paid_repair', 'guide_contact_seller', 'prepare_human_handoff', 'ask_product',
                    'request_proof', 'run_troubleshooting', 'search_knowledge']
ROUTES = {
    'FAQ_CACHE': ('固定问答', 'Reviewed FAQ'), 'GENERAL_SUPPORT_CACHE': ('通用支持', 'General support'), 'LONG_TAIL_CACHE': ('审核策略', 'Reviewed strategy'),
    'LONG_TAIL_STRATEGY': ('核查策略', 'Review strategy'), 'GROUNDED_LLM': ('模型按证据生成', 'Grounded model'), 'GROUNDED_LLM_NOT_COVERED': ('资料未覆盖，如实说明', 'Evidence does not cover it'), 'SOURCE_FALLBACK': ('展示资料原文', 'Source fallback'),
    'ERROR_CODE_WORKFLOW': ('错误码流程', 'Error-code workflow'), 'ERROR_CODE_SOURCE': ('错误码资料', 'Error-code source'), 'ERROR_CODE_CLARIFICATION': ('追问错误码', 'Ask for code'),
    'WORKFLOW_FOLLOWUP': ('继续排障流程', 'Workflow follow-up'), 'PRODUCT_CLARIFICATION': ('先澄清产品', 'Clarify product'), 'ORDER_CANDIDATES': ('候选订单', 'Order candidates'),
    'ORDER_SELECTION': ('确认订单', 'Confirm order'), 'ORDER_NOT_FOUND': ('订单未找到', 'Order not found'), 'WARRANTY_CHECK': ('质保核算', 'Warranty check'),
    'DEALER_LOOKUP': ('渠道名录', 'Dealer lookup'), 'HUMAN_REVIEW': ('转人工复核', 'Human review'), 'SOURCE_CONFLICT': ('资料冲突', 'Source conflict'),
    'ATTEMPTED_STEPS_REVIEW': ('复核已试步骤', 'Review attempted steps'), 'DEPENDENCY_FALLBACK': ('依赖故障兜底', 'Dependency fallback'), 'WORKFLOW': ('规则答复', 'Rule reply'),
}
WARRANTY = {'VALID': ('在保', 'In warranty'), 'EXPIRED': ('已过保', 'Expired'), 'PENDING_RECHECK': ('质保待重核', 'Recheck warranty')}
DEALER = {'AUTHORIZED': ('授权渠道', 'Authorized'), 'NOT_AUTHORIZED': ('非授权渠道', 'Not authorized'), 'NO_MATCH': ('名录未匹配', 'No match')}


def project(case, text, order, citations, allowed, forbidden, route, lang='zh', turn=1, products=()):
    pick = (lambda pair: pair[1]) if lang == 'en' else (lambda pair: pair[0])
    nodes, edges, mentions = {}, [], []

    def node(ident, cls, label, detail='', url=None):
        nodes.setdefault(ident, {'id': ident, 'cls': cls, 'label': str(label), 'detail': str(detail), 'url': url})
        return ident

    def edge(a, b, rel):
        if a in nodes and b in nodes and a != b and not any(e['from'] == a and e['to'] == b for e in edges):
            edges.append({'from': a, 'to': b, 'rel': rel})

    def mention(phrase, ident):
        if phrase and ident in nodes and not any(m['text'].lower() == phrase.lower() for m in mentions):
            mentions.append({'text': phrase, 'node': ident})

    said = re.sub(r'\s+', ' ', text).strip()
    utterance = node(f'turn:{turn}', 'Utterance', said[:14] + ('…' if len(said) > 14 else ''), said)
    current = case.get('product') or {}
    pn = current.get('id')
    lowered = text.lower()

    # Alias and product, including the ambiguity that forces a clarifying question.
    if 's1 pro' in lowered:
        alias = node('alias:S1 Pro', 'Alias', 'S1 Pro', '同名：可能是扫地机 T2080，也可能是吸奶器 T8D04。' if lang != 'en' else 'Same name for a vacuum (T2080) and a breast pump (T8D04).')
        mention(text[lowered.index('s1 pro'):lowered.index('s1 pro') + 6], alias)
        edge(utterance, alias, '提到' if lang != 'en' else 'mentions')
        for candidate in ('T2080', 'T8D04'):
            info = next((p for p in products if p['id'] == candidate), {})
            if case.get('product_state') == 'CONFLICTED' or candidate == pn:
                node('pn:' + candidate, 'Product', candidate, info.get('name', candidate))
                edge(alias, 'pn:' + candidate, '候选' if lang != 'en' else 'candidate')
    if pn:
        product = node('pn:' + pn, 'Product', pn, current.get('name', pn))
        for phrase in sorted([pn] + list(current.get('aliases', [])), key=len, reverse=True):
            at = lowered.find(phrase.lower())
            if at >= 0 and 's1 pro' not in phrase:
                mention(text[at:at + len(phrase)], product)
                edge(utterance, product, '提到' if lang != 'en' else 'mentions')
                break

    # Order and the specific line items in scope.
    if order.get('status') == 'FOUND':
        record = order['order']
        order_id = node('order:' + record['order_id'], 'Order', record['order_id'], '订单归属尚未核验。' if lang != 'en' else 'Ownership not verified.')
        at = lowered.find(record['order_id'].lower())
        if at >= 0:
            mention(text[at:at + len(record['order_id'])], order_id)
            edge(utterance, order_id, '提到' if lang != 'en' else 'mentions')
        for item in record['items'][:3]:
            sku = item.get('SKU')
            if not sku or (case.get('selected_sku') and item.get('SKU') != case['selected_sku'] and len(record['items']) > 1 and case.get('service_intent') != 'shipping'):
                continue
            line = node('line:' + record['order_id'] + ':' + sku, 'OrderLine', sku, f"质保至 {item.get('质保结束日期') or '未知'}", '/api/sources/order-' + str(item['原文行号']))
            edge(order_id, line, '明细' if lang != 'en' else 'line item')
            if pn and sku.startswith(pn):
                edge(line, 'pn:' + pn, 'SKU 前缀' if lang != 'en' else 'SKU prefix')
            if case.get('service_intent') == 'shipping' and item.get('物流单号'):
                track = node('track:' + sku, 'Logistics', re.sub(r'\s+', ' ', str(item.get('物流状态') or '物流记录'))[:16], re.sub(r'\s+', ' ', str(item.get('物流单号')))[:80])
                edge(line, track, '物流' if lang != 'en' else 'shipment')
    elif order.get('status') == 'NOT_FOUND' and case.get('order_id'):
        missing = node('order:' + case['order_id'], 'Order', case['order_id'], '资料中查无此订单。' if lang != 'en' else 'Not in the records.')
        mention(case['order_id'], missing)
        edge(utterance, missing, '提到' if lang != 'en' else 'mentions')

    # Intent and problem type: what the sentence is about.
    intent = case.get('service_intent')
    if intent in INTENTS:
        zh, en, pattern = INTENTS[intent]
        intent_id = node('intent:' + intent, 'Intent', en if lang == 'en' else zh, '')
        edge(utterance, intent_id, '意图' if lang != 'en' else 'intent')
        hit = re.search(pattern, text, re.I)
        if hit:
            mention(hit.group(0), intent_id)
    topic_ids = []
    for key in sorted(qa.topics(text, pn) if pn else ()):
        if key in TOPICS and key in qa.PATTERNS:
            topic = node('topic:' + key, 'Topic', pick(TOPICS[key]), '')
            topic_ids.append(topic)
            edge(utterance, topic, '问题' if lang != 'en' else 'problem')
            hit = re.search(qa.PATTERNS[key], text, re.I)
            if hit:
                mention(hit.group(0), topic)

    # Error codes, scoped to the product when one is known.
    codes = []
    for code in {c.upper() for c in ERROR_CODE.findall(text)} - NOT_CODES:
        if re.fullmatch(r'(?:19|20)\d\d', code):
            continue
        ident = node('code:' + code, 'ErrorCode', code, '同一错误码在不同型号上要分别解释。' if lang != 'en' else 'Explained per product.')
        codes.append(ident)
        at = lowered.find(code.lower())
        mention(text[at:at + len(code)] if at >= 0 else code, ident)
        edge(utterance, ident, '提到' if lang != 'en' else 'mentions')
        if pn:
            edge('pn:' + pn, ident, '出现' if lang != 'en' else 'has code')

    # Decision state: the rules that bound the reply.
    rule = node('rule:decision', 'Rule', '决策规则' if lang != 'en' else 'Decision rules', '由代码确定性计算，模型不能绕过。' if lang != 'en' else 'Computed by code; the model cannot override.')
    if case.get('warranty') in WARRANTY:
        state = node('state:warranty:' + case['warranty'], 'State', pick(WARRANTY[case['warranty']]), '')
        edge(state, rule, '输入' if lang != 'en' else 'input')
        for ident in [k for k in nodes if k.startswith('line:')]:
            edge(ident, state, '质保' if lang != 'en' else 'warranty')
    if case.get('dealer') in DEALER:
        state = node('state:dealer:' + case['dealer'], 'State', pick(DEALER[case['dealer']]), '')
        edge(state, rule, '输入' if lang != 'en' else 'input')
    if case.get('troubleshooting') in ('USER_REPORTED_FAILED', 'FAILED'):
        state = node('state:troubleshooting', 'State', '排障未解决' if lang != 'en' else 'Steps failed', '')
        edge(state, rule, '输入' if lang != 'en' else 'input')
    if pn:
        edge('pn:' + pn, rule, '已确认' if lang != 'en' else 'confirmed')
    else:
        edge(utterance, rule, '未确认产品' if lang != 'en' else 'no product yet')
    for name in [a for a in forbidden if a in ACTIONS][:2]:
        edge(rule, node('action:' + name, 'Forbidden', '禁止：' + pick(ACTIONS[name]) if lang != 'en' else 'Blocked: ' + ACTIONS[name][1], ''), '禁止' if lang != 'en' else 'blocks')
    for name in [a for a in ALLOWED_PRIORITY if a in allowed][:2]:
        edge(rule, node('action:' + name, 'Allowed', '允许：' + pick(ACTIONS[name]) if lang != 'en' else 'Allowed: ' + ACTIONS[name][1], ''), '允许' if lang != 'en' else 'allows')

    # Sources and the reply they support.
    reply = node(f'reply:{turn}', 'Reply', pick(ROUTES.get(route, ('答复', 'Reply'))), f'答复路径：{route}' if lang != 'en' else f'Route: {route}')
    edge(rule, reply, '约束' if lang != 'en' else 'bounds')
    for citation in citations[:4]:
        ident, kind = citation.get('id'), citation.get('kind')
        if kind == 'knowledge':
            title = citation.get('title') or citation.get('label') or ident
            item = node('kb:' + ident, 'KnowledgeItem', title[:34], title, citation.get('url'))
            if pn:
                edge('pn:' + pn, item, '按 PN 限定' if lang != 'en' else 'scoped by PN')
            for origin in codes + topic_ids:
                edge(origin, item, '查到' if lang != 'en' else 'finds')
            evidence = node('ev:' + ident, 'Evidence', '原文 ' + ident, citation.get('label', ''), citation.get('url'))
            edge(item, evidence, '溯源' if lang != 'en' else 'source')
            edge(evidence, reply, '依据' if lang != 'en' else 'supports')
        elif kind == 'strategy':
            item = node('strategy:' + ident, 'ReviewStrategy', '核查策略', citation.get('label', ''), citation.get('url'))
            edge(item, reply, '参考' if lang != 'en' else 'guides')
        elif kind == 'order':
            line = next((k for k in nodes if k.startswith('line:') and nodes[k]['url'] == citation.get('url')), None)
            if line:
                edge(line, reply, '依据' if lang != 'en' else 'supports')
        elif kind == 'dealer':
            item = node('dealer:directory', 'Dealer', '经销商名录' if lang != 'en' else 'Dealer list', citation.get('label', ''), citation.get('url'))
            edge(item, reply, '依据' if lang != 'en' else 'supports')
    return {'turn': turn, 'nodes': list(nodes.values()), 'edges': edges, 'mentions': mentions}
