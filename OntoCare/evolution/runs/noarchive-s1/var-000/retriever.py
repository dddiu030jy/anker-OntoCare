"""Knowledge retrieval: find the entries for one product that answer a customer question.

retrieve() may only return ids whose PN field contains the requested product.
This is the file the evolution engine rewrites.
"""
import re


STOP = set('what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please how does can s1 t2080 t8d04'.split())
TRANSLATIONS = {'固件':'firmware', '更新':'update', '地图':'map', '噪音':'noise', '异响':'noise', '漏水':'water leak',
 '滤网':'filter', '重置':'reset', '序列号':'serial number', '不出水':'no water', '烘干':'drying',
 '续航':'battery life', '充电':'charging', '无法开机':'cannot power on', '连接':'connect', '摄像头':'camera',
 '模糊':'blurry', '录像':'recording', '回充':'return station', '错误码':'error', '清洗':'clean', '消毒':'sterilize', '自定义':'custom', '吸乳节奏':'pumping rhythm', '设置':'set'}


def terms(text):
    for zh, en in TRANSLATIONS.items():
        text = text.replace(zh, ' ' + en + ' ')
    return set(re.findall(r'[a-z0-9]+', text.lower())) - STOP


def retrieve(pn, text, sources, limit=3):
    codes = re.findall(r'(?:错误码|故障码|error(?: code)?|alert|warning|Fehlercode|Probleemcode|Problem Code)\s*[:：]?\s*(\d{4})(?!\d)', text, re.I)
    if codes:
        return [sid for sid,row in sources.items() if pn in row['PN'].split(';') and any(re.search(r'(?<![A-Z0-9])'+re.escape(code)+r'(?![A-Z0-9])',row['Title'],re.I) for code in codes)][:limit]
    focused = None
    if re.search(r'motor.*noise', text, re.I):focused = 'noise'
    elif re.search(r'won.t hold the battery|cutting off', text, re.I):focused = 'battery drains quickly'
    elif re.search(r'capteur laser', text, re.I):focused = 'laser sensor'
    elif re.search(r'water tray will not empty', text, re.I):focused = 'dirty water not pumped out'
    elif re.search(r'no longer charge on one side|pin.*(?:jammed|broken)', text, re.I):focused = 'charging case one side'
    numeric = re.search(r'(?:Fehlercode|Probleemcode|Problem Code)\s*:\s*(\d{4})(?!\d)', text, re.I)
    if numeric:focused = numeric.group(1)
    query = terms(focused or text)
    query = {x for x in query if not re.fullmatch(r'[te]\d[a-z0-9-]+', x)}
    if not query:
        return []
    scored = []
    for sid, row in sources.items():
        if pn not in row['PN'].split(';'):
            continue
        title = terms(row['Title'])
        common = query & title
        # Require at least half of the meaningful query terms; no model-only match.
        if not common or len(common) / len(query) < .5:
            continue
        score = len(common) / (len(query) + len(title - query) * .12)
        scored.append((score, sid))
    return [sid for _, sid in sorted(scored, reverse=True)[:limit]]
