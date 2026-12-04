"""Knowledge retrieval: find the entries for one product that answer a customer question."""

import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens doesn t don doesn do did has have had which who
whom solocam camera e25 e28 c20 s340 t2352 t2353 t2280 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many long act acts acting hold dont know mean means exactly actually'''.split())

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise', '怪声': 'abnormal noise',
 '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory', '序列号': 'serial number',
 '不出水': 'no water', '烘干': 'dry drying', '续航': 'battery last', '充电座': 'base station charging',
 '充电': 'charging', '无法开机': 'cannot power on', '连接': 'connect', '摄像头': 'camera', '模糊': 'blurry',
 '录像': 'recording', '录制': 'recording', '回充': 'return station', '错误码': 'error', '清洗': 'clean',
 '消毒': 'sterilize', '自定义': 'custom', '吸乳节奏': 'pumping rhythm custom', '设置': 'set', '添加': 'adding add app',
 '二维码': 'qr code', '太阳能': 'solar', '电池': 'battery', '吸力': 'suction', '拖地': 'mopping mop',
 '拖布': 'mop', '水痕': 'streaks', '条纹': 'streaks', '地毯': 'carpet', '边刷': 'side brush',
 '滚刷': 'roller brush', '吸奶器': 'pump', '加热': 'heating', '乳头': 'nipples', '弹性': 'elastic',
 '语音助手': 'alexa google assistant smart home', '第三方': '3rd-party smart home', '通知': 'notifications',
 '推送': 'notifications', '熟人': 'familiar face', '存储卡': 'memory card', '内存卡': 'memory card',
 '墙边': 'walls corners', '墙角': 'walls corners', '角落': 'corners', '基站': 'base station', '集尘袋': 'dust bag',
 '卡住': 'trapped', '被困': 'trapped', '脏': 'dirty', '吸尘': 'vacuums', '差别': 'difference', '区别': 'difference',
 '全天': 'continuous', '连续录': 'continuous recording', '手机': 'app', '倒计时': 'countdown',
 '通信': 'communication', '水箱': 'water tank', '不工作': 'stop working completely', '续': 'last',
 '多久': 'how long', '使用时间': 'last', '按键': 'button', '同时按': 'button', '无法': 'cannot', '失败': 'fails',
 '声音': 'audio noise', '清扫': 'cleaning', '打扫': 'cleaning', '扫地机': 'vacuum', '清洁': 'cleaning',
 '吸不干净': 'poor cleaning weak suction', '漏扫': 'poor cleaning', '地板': 'floor', '指示灯': 'indicator light',
 '喇叭口': 'flange', '接触点': 'contact point', '夜视': 'night vision', '夜间': 'night', '晚上': 'night',
 '画面': 'image', '保险': 'insurance', '柜子': 'cabinet', '只吸尘': 'vacuum only', '厚地毯': 'carpet',
 '离线': 'offline', '重新连': 'reconnect connect', '连不上': 'connect fail', '上网': 'wifi',
 '分辨': 'recognize', '识别': 'recognize', '一边': 'while', '电量': 'battery level', '异常': 'abnormal',
 '传感器': 'sensor', '保养': 'maintenance', '耗材': 'accessories', '清洁液': 'cleaning solution',
 '购买': 'buy purchase', '价格': 'price', '保修': 'warranty', '退货': 'return refund',
 '曲线': 'curve', '节奏': 'rhythm', '过充': 'overcharge battery protection', '保护': 'protection',
 '烫': 'burn hot', '皮肤': 'skin', '断电': 'power off', '断开': 'disconnect', '删除': 'deleted', '删掉': 'deleted',
 '开机': 'power on', '关机': 'power off', '闪': 'flashing', '红色': 'red', '日志': 'log', '升级': 'update upgrade',
 '洗拖布': 'mop washing', '报错': 'error', '故障': 'error fault', '撞': 'collide bump', '障碍': 'obstacles',
 '出水': 'water', '水泵': 'water pump', '安装': 'install', '耗电': 'battery power', '功能': 'feature',
 '怎么用': 'how use', '怎么开': 'how turn on', '开启': 'turn on', '关闭': 'turn off', '卡顿': 'lag',
 '不亮': 'not light', '没反应': 'no response', '不动': 'not moving', '过热': 'overheat', '发烫': 'hot burn',
 '吵': 'noise loud', '嗡嗡': 'noise', '缺水': 'insufficient water', '顽固': 'stubborn', '污渍': 'stains',
 '出奶': 'milk output', '吸不出': 'no suction milk', '往下掉': 'drain dropping', '掉电': 'drain',
 '太阳能板': 'solar panel', '完全': 'completely', '突然': 'suddenly', '次数': 'sessions',
 '坏了': 'broken', '破裂': 'broke', '裂': 'broke',
}
TRANSLATIONS.pop('怎么开', None)
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {
    'charg': 'charg', 'charge': 'charg', 'drain': 'drain', 'fail': 'fail', 'stuck': 'trapped',
    'trap': 'trapped', 'communicat': 'communication', 'qr': 'qr', 'abnormal': 'abnormal',
    'dirty': 'dirty', 'streak': 'streaks', 'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa',
    'power': 'power', 'weak': 'weak', 'warm': 'heat', 'warming': 'heat', 'heat': 'heat',
    'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty', 'filthy': 'dirty',
    'reconnect': 'connect', 'disconnect': 'connect', 'anomaly': 'abnormal',
    'abnormality': 'abnormal', 'insur': 'insurance', 'insurance': 'insurance',
    'cabinet': 'cabinet', 'furniture': 'cabinet', 'dark': 'night', 'nighttime': 'night',
    'blur': 'blurry', 'rug': 'carpet', 'carpets': 'carpet', 'battery': 'battery',
    'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last', 'upgrad': 'update', 'upgrade': 'update',
    'delet': 'deleted', 'deleted': 'deleted', 'bump': 'collide', 'collid': 'collide',
    'collide': 'collide', 'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge',
    'overcharge': 'overcharge', 'rhythm': 'rhythm', 'exception': 'abnormal', 'hotter': 'burn',
    'died': 'stop', 'dead': 'stop', 'broken': 'broke', 'cracked': 'broke', 'crack': 'broke',
    'holder': 'tank', 'drains': 'drain', 'offline': 'offline',
    'homebase': 'station', 'way': 'obstacle', 'nothing': 'no',
    'lot': 'excessive', 'lots': 'excessive'
}


def stem(w):
    w = SYN.get(w, w)
    if len(w) > 4 and w.endswith('ies'):
        w = w[:-3] + 'y'
    elif len(w) > 4 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    if len(w) > 5 and w.endswith('ing'):
        w = w[:-3]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 4 and w.endswith('ed'):
        w = w[:-2]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    if len(w) > 3 and w.endswith('e'):
        w = w[:-1]
    return SYN.get(w, w)


def translate(text):
    for zh in _TKEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


_MODEL = re.compile(r'[te]\d{4}[a-z0-9]*|s\d{3}')
_CJK = re.compile(r'[\u3400-\u9fff]+')


def cjk_grams(text):
    out = []
    for run in _CJK.findall(str(text)):
        ln = len(run)
        if ln == 1:
            out.append('zj:' + run)
        for n in (2, 3):
            for i in range(ln - n + 1):
                out.append('zj:' + run[i:i + n])
    return out


def _normalize(text):
    t = translate(str(text))
    t = re.sub(r'\b(?:alexa|google(?:\s+assistant)?|assistant|homekit|smartthings|wink|nest|home\s+assistant)\b',
               ' smart home platform ', t, flags=re.I)
    t = re.sub(r'\b24\s*/\s*7\b', ' continuous ', t, flags=re.I)
    t = re.sub(r'\bturn(?:ing|s|ed)?\s+(?:it\s+)?on\b', ' power on ', t, flags=re.I)
    t = re.sub(r'\bturn(?:ing|s|ed)?\s+(?:it\s+)?off\b', ' power off ', t, flags=re.I)
    t = re.sub(r'\bswitch(?:ing|es|ed)?\s+(?:it\s+)?on\b', ' power on ', t, flags=re.I)
    t = re.sub(r'\bhome\s*base\b|\bhomebase\b', ' base station ', t, flags=re.I)
    if re.search(r'\brecord', t, re.I):
        t = re.sub(r'(?<!\d)24(?!\d)', ' continuous ', t)
    if re.search(r'\b(?:milk|pump|breast)\b', t, re.I):
        t = re.sub(r'\bflow\b', ' output ', t, flags=re.I)
        t = re.sub(r'\bdown\b', ' unstable ', t, flags=re.I)
    return t


def seq(text):
    translated = _normalize(text)
    toks = re.findall(r'[a-z0-9]+', translated.lower())
    out = []
    for t in toks:
        if _MODEL.fullmatch(t):
            continue
        if t in STOP:
            continue
        out.append(stem(t))
    out.extend(cjk_grams(text))
    return out


def terms(text):
    return set(seq(text))


def bigrams(s):
    return {frozenset((s[i], s[i + 1])) for i in range(len(s) - 1) if s[i] != s[i + 1]}


GROUPS = [
    (('camera', 'cameras', 'solocam', 'doorbell', 'cam'), ('camera', 'cameras', 'solocam', 'cam', 'doorbell')),
    (('vacuum', 'vacuums', 'sweeper', 'robovac', 'robot', 'mop', 'mops', 'mopping', 'carpet', 'carpets'),
     ('vacuum', 'vacuums', 'robot', 'omni', 'mop', 'mopping', 'sweeper')),
    (('pump', 'pumps', 'pumping', 'breast', 'milk', 'nipple', 'nipples', 'flange', 'lactation'),
     ('pump', 'pumps', 'pumping', 'breast', 'milk')),
]

_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]

    rows = []
    tokcount = {}
    for sid, row in sources.items():
        try:
            if pn not in str(row.get('PN', '')).split(';'):
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            questions = str(row.get('Questions', '') or '')
            tseq = seq(title)
            cseq = seq(content[:1800])
            qseq = seq(questions)
            tb = bigrams(tseq)
            norm_title = _normalize(title).lower()
            traw = frozenset(re.findall(r'[a-z0-9]+', norm_title))
            codeset = set(re.findall(r'(?<![A-Za-z0-9])(\d{3,4})(?![A-Za-z0-9])', title + ' ' + content[:1000]))
            rows.append((sid, set(tseq), set(cseq), set(qseq), tb, traw, codeset))
            for w in set(re.findall(r'[a-z]+', norm_title)):
                tokcount[w] = tokcount.get(w, 0) + 1
        except Exception:
            continue

    n = len(rows) or 1
    df = {}
    for r in rows:
        for w in r[1] | r[2] | r[3]:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + n / d) for w, d in df.items()}

    domains = set()
    for gi, (_cues, twords) in enumerate(GROUPS):
        cnt = max([tokcount.get(w, 0) for w in twords] or [0])
        if cnt >= 2 and cnt >= 0.08 * n:
            domains.add(gi)

    if len(_cache) > 6:
        _cache.clear()
    _cache[key] = (rows, idf, tokcount, n, domains)
    return _cache[key]


def _guard_ok(low, domains):
    qwords = set(re.findall(r'[a-z]+', low))
    matched = set()
    for gi, (cues, _twords) in enumerate(GROUPS):
        if qwords & set(cues):
            matched.add(gi)
    if not matched:
        return True
    if not domains:
        return True
    return bool(matched & domains)


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []
        text = str(text)
        rows, idf, tokcount, n, domains = _index(pn, sources)
        if not rows:
            return []

        low = _normalize(text).lower()
        if not _guard_ok(low, domains):
            return []

        qseq = seq(text)
        query = set(qseq)
        q = {w for w in query if w in idf}
        if not q:
            return []
        qb = bigrams(qseq)

        codes = re.findall(
            r'(?:错误码|故障码|error(?:\s*code)?|alert|warning)\s*[:：]?\s*(\d{3,4})(?!\d)',
            text, re.I)
        bare = re.findall(r'(?<![A-Za-z0-9])(\d{3,4})(?![A-Za-z0-9])', text)
        cands = list(dict.fromkeys(codes if codes else bare))

        code_ids = set()
        if cands:
            for row in rows:
                if any(c in row[6] for c in cands):
                    code_ids.add(row[0])
        if codes and not code_ids:
            return []
        allowed = code_ids if code_ids else None

        total = sum(idf[w] for w in q) or 1e-9
        max_q = max([idf[w] for w in q] or [0])
        pn_lower = str(pn).lower()

        scored = []
        for row in rows:
            sid, t, c, qs, tb, traw, _codeset = row
            if allowed is not None and sid not in allowed:
                continue

            tm = q & t
            qm = (q & qs) - tm
            cm = (q & c) - tm - qm
            if not tm and not qm and len(cm) < 2:
                continue

            tms = sum(idf[w] for w in tm)
            qms = sum(idf[w] for w in qm)
            cms = sum(idf[w] for w in cm)
            ev = tms + 0.45 * qms + 0.18 * cms
            cov = ev / total

            title_total = sum(idf[w] for w in t) or 1e-9
            tcov = tms / title_total
            extra = sum(idf[w] for w in t - q)
            denom = tms + 0.45 * qms + 0.22 * extra + 1e-9
            focus = (tms + 0.45 * qms) / denom

            score = cov * (0.55 + 0.45 * focus)
            score *= 0.88 + 0.24 * min(1.0, tcov)
            if qb and tb:
                score *= 1 + 0.12 * min(2, len(qb & tb))
            if pn_lower and pn_lower in traw:
                score *= 1.06

            max_tidf = max([idf[w] for w in tm] or [0])
            scored.append((score, sid, len(tm), max_tidf))

        if not scored:
            return []
        scored.sort(key=lambda x: (-x[0], -x[2]))

        best = scored[0][0]
        second = scored[1][0] if len(scored) > 1 else 0.0
        if best < 0.06:
            return []
        if best < 0.14:
            strong_single = scored[0][3] >= 0.65 * max_q
            if not (scored[0][2] >= 2 or strong_single or best >= 1.35 * second):
                return []

        floor = max(0.06, 0.66 * best)
        return [sid for s, sid, _tc, _mi in scored[:limit] if s >= floor]
    except Exception:
        return []
