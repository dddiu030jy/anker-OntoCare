"""Knowledge retrieval: find the entries for one product that answer a customer question.

retrieve() may only return ids whose PN field contains the requested product.
"""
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
 '全天': '24/7 continuous', '连续录': 'continuous recording', '手机': 'app', '倒计时': 'countdown',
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
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {'charg': 'charg', 'charge': 'charg', 'drain': 'drain', 'fail': 'fail', 'stuck': 'trapped', 'trap': 'trapped',
       'communicat': 'communication', 'qr': 'qr', 'abnormal': 'abnormal', 'dirty': 'dirty', 'streak': 'streaks',
       'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa', 'power': 'power', 'weak': 'weak',
       'warm': 'heat', 'warming': 'heat', 'heat': 'heat', 'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty',
       'filthy': 'dirty', 'reconnect': 'connect', 'disconnect': 'connect', 'anomaly': 'abnormal',
       'abnormality': 'abnormal', 'insur': 'insurance', 'insurance': 'insurance', 'cabinet': 'cabinet',
       'furniture': 'cabinet', 'dark': 'night', 'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet',
       'carpets': 'carpet', 'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last',
       'upgrad': 'update', 'upgrade': 'update', 'delet': 'deleted', 'deleted': 'deleted', 'bump': 'collide',
       'collid': 'collide', 'collide': 'collide', 'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge',
       'overcharge': 'overcharge', 'rhythm': 'rhythm', 'exception': 'abnormal', 'hotter': 'burn',
       'died': 'stop', 'dead': 'stop', 'broken': 'broke', 'cracked': 'broke', 'crack': 'broke',
       'holder': 'tank', 'drains': 'drain', 'offline': 'offline', 'turn': 'power'}


def stem(w):
    if len(w) > 5 and w.endswith('ing'):
        w = w[:-3]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 4 and w.endswith('ed'):
        w = w[:-2]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 4 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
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


def seq(text):
    text = translate(text)
    toks = re.findall(r'[a-z0-9]+', text.lower())
    out = []
    for t in toks:
        if _MODEL.fullmatch(t):
            continue
        if t in STOP:
            continue
        out.append(stem(t))
    return out


def terms(text):
    return set(seq(text))


# device-type guard: query words -> title words that must occur in the product's titles
GROUPS = [
    (('camera', 'cameras', 'cam', 'webcam', 'doorbell', 'solocam'),
     ('camera', 'cameras', 'cam', 'doorbell', 'solocam')),
    (('vacuum', 'vacuums', 'sweeper', 'robovac', 'robot'),
     ('vacuum', 'vacuums', 'robovac', 'robot', 'omni', 'sweeper')),
    (('pump', 'pumps', 'pumping', 'breast', 'lactation'),
     ('pump', 'pumps', 'pumping', 'breast', 'lactation', 'milk')),
]

_CODE_STRONG = re.compile(
    r'(?:错误码|故障码|error(?:\s*code)?|alert|warning|fehlercode|probleemcode|problem\s*code|\btip\b|\bcode\b)'
    r'\s*[:：]?\s*(\d{3,4})(?!\d)', re.I)
_CODE_NUM = re.compile(r'(?<![A-Za-z0-9])(\d{3,4})(?![A-Za-z0-9])')
_DATE = re.compile(r'(?<!\d)(\d{4})[-/.]\d{1,2}[-/.]\d{1,2}')

_LABEL = re.compile(r'^[^:：\n]{1,40}[:：]')

_cache = {}


def _codes(text):
    strong = []
    for m in _CODE_STRONG.finditer(text):
        c = m.group(1)
        if c not in strong:
            strong.append(c)
    dates = set(_DATE.findall(text))
    weak = []
    for c in _CODE_NUM.findall(text):
        if c in strong or c in dates:
            continue
        if c not in weak:
            weak.append(c)
    return strong, weak


def _weak_terms(text):
    """Tokens that come from the head of `Label: value` lines of a pasted support form."""
    keys = []
    for line in text.splitlines():
        m = _LABEL.match(line)
        if not m:
            continue
        head = m.group(0)[:-1].strip()
        if not head or len(head.split()) > 5:
            continue
        keys.append(head)
    if len(keys) < 2:
        return set()
    out = set()
    for k in keys:
        out |= set(seq(k))
    return out


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    got = _cache.get(key)
    if got is not None:
        return got
    rows = []
    tokcount = {}
    for sid, row in sources.items():
        try:
            pns = [p.strip() for p in str(row.get('PN', '')).split(';')]
            if pn not in pns:
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            questions = str(row.get('Questions', '') or '')
            tt = terms(title)
            qt = terms(questions)
            ct = terms(content[:1500])
            tcodes = set(_CODE_NUM.findall(title))
            rows.append((sid, tt, qt, ct, tcodes))
            for w in set(re.findall(r'[a-z]+', title.lower())):
                tokcount[w] = tokcount.get(w, 0) + 1
        except Exception:
            continue
    n = len(rows) or 1
    df = {}
    for r in rows:
        for w in r[1] | r[2] | r[3]:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1.0 + n / (1.0 + d)) for w, d in df.items()}
    out = (rows, idf, tokcount, n)
    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = out
    return out


def _guard_ok(low, tokcount, n):
    q = set(re.findall(r'[a-z]+', low.replace('water pump', ' ')))
    asked = 0
    others = []
    for qwords, twords in GROUPS:
        cnt = max([tokcount.get(w, 0) for w in twords] or [0])
        if q & set(qwords):
            asked = max(asked, cnt)
        else:
            others.append(cnt)
    if asked > 0:
        return True
    if not others:
        return True
    # query names a device family this product never mentions while another family dominates
    return max(others) < 0.2 * n


def _rank(rows, q, idf, total, restrict=None):
    out = []
    for sid, tt, qt, ct, _tc in rows:
        if restrict is not None and sid not in restrict:
            continue
        m = 0.0
        tms = 0.0
        nt = 0
        for t, w in q.items():
            iv = w * idf[t]
            if t in tt:
                m += iv
                tms += iv
                nt += 1
            elif t in qt:
                m += 0.95 * iv
            elif t in ct:
                m += 0.35 * iv
        if m <= 0.0:
            continue
        unm = 0.0
        for t in tt:
            if t not in q:
                unm += idf.get(t, 0.0)
        tp = tms / (tms + 0.4 * unm + 1e-9)
        out.append(((m / total) * (0.55 + 0.45 * tp), sid, nt))
    out.sort(key=lambda x: (-x[0], x[1]))
    return out


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []
        text = str(text)
        rows, idf, tokcount, n = _index(pn, sources)
        if not rows:
            return []

        qseq = seq(text)
        weak = _weak_terms(text)
        q = {}
        for t in qseq:
            if t not in idf:
                continue
            w = 0.25 if t in weak else 1.0
            if q.get(t, 0.0) < w:
                q[t] = w
        if not q:
            return []
        known = len(q) / max(1, len(set(qseq)))
        if known < 0.30:
            return []
        total = sum(w * idf[t] for t, w in q.items())
        if total <= 0:
            return []

        strong, weakcode = _codes(text)
        if strong or weakcode:
            hit = set()
            for sid, _tt, _qt, _ct, tc in rows:
                if any(c in tc for c in strong) or any(c in tc for c in weakcode):
                    hit.add(sid)
            if hit:
                ranked = _rank(rows, q, idf, total, hit)
                if ranked:
                    top = ranked[0][0]
                    return [sid for s, sid, _x in ranked[:limit] if s >= 0.5 * top]
                return []
            if strong:
                return []

        low = translate(text).lower()
        if not _guard_ok(low, tokcount, n):
            return []

        ranked = _rank(rows, q, idf, total)
        if not ranked:
            return []
        best = ranked[0][0]
        second = ranked[1][0] if len(ranked) > 1 else 0.0
        if best < 0.12:
            return []
        if best < 0.30 and ranked[0][2] < 2 and best < 1.5 * second:
            return []
        floor = max(0.6 * best, 0.10)
        return [sid for s, sid, _x in ranked[:limit] if s >= floor]
    except Exception:
        return []
