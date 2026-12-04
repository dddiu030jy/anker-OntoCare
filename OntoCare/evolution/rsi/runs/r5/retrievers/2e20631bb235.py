"""Knowledge retrieval: find the entries for one product that answer a customer question.

Structural (not product specific) improvements:
  * form/ticket headers ("<label>: <value>") are stripped, the value is kept;
  * the per-entry `Questions` paraphrases are indexed as a second title;
  * query terms are weighed by how discriminative they are inside this product,
    so boilerplate and generic words cannot outvote the salient ones;
  * error codes are matched as real 4-digit codes (dates/years excluded).
"""

import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens don t don doesn do did has have had which who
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
       'anomal': 'abnormal', 'abnormality': 'abnormal', 'exception': 'abnormal',
       'insur': 'insurance', 'insurance': 'insurance', 'cabinet': 'cabinet',
       'furniture': 'cabinet', 'dark': 'night', 'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet',
       'carpets': 'carpet', 'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last',
       'upgrad': 'update', 'upgrade': 'update', 'delet': 'deleted', 'bump': 'collide',
       'collid': 'collide', 'collide': 'collide', 'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge',
       'rhythm': 'rhythm', 'hotter': 'burn', 'died': 'stop', 'dead': 'stop',
       'holder': 'tank', 'drains': 'drain'}


def stem(w):
    if len(w) > 4 and w.endswith('ied'):
        w = w[:-3] + 'y'
    elif len(w) > 4 and w.endswith('ies'):
        w = w[:-3] + 'y'
    elif len(w) > 5 and w.endswith('ing'):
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


def bigrams(s):
    return {frozenset((s[i], s[i + 1])) for i in range(len(s) - 1) if s[i] != s[i + 1]}


# ---- structural cleaning ---------------------------------------------------

_LABEL = re.compile(r'^\s*([^\s:：][^:：\n]{0,40})[:：]\s*(.*)$')


def strip_labels(text):
    """Drop '<label>: ' prefixes (form fields, ticket headers); keep the value."""
    out = []
    for line in str(text).splitlines():
        m = _LABEL.match(line)
        if m:
            label, val = m.group(1), m.group(2)
            if len(label.split()) <= 4 and not re.search(r'[.!?]', label):
                line = val
        out.append(line)
    return '\n'.join(out)


def _yearish(code):
    try:
        return 1900 <= int(code) <= 2099
    except Exception:
        return False


def _find_codes(text):
    out = []
    for m in re.finditer(r'(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9])', text):
        c = m.group(1)
        e = m.end(1)
        if text[e:e + 1] in '-/.' and text[e + 1:e + 2].isdigit():
            continue  # part of a date
        if c not in out:
            out.append(c)
    return out


# ---- index -----------------------------------------------------------------

GROUPS = [
    (('camera', 'cameras', 'solocam', 'doorbell', 'cam'), ('camera', 'cameras', 'solocam', 'cam', 'doorbell')),
    (('vacuum', 'vacuums', 'sweeper', 'robovac', 'robot', 'mop', 'mops', 'mopping', 'carpet', 'carpets'),
     ('vacuum', 'vacuums', 'robot', 'omni', 'mop', 'mopping', 'sweeper')),
    (('pump', 'pumps', 'pumping', 'breast', 'milk', 'nipple', 'nipples', 'flange', 'lactation'),
     ('pump', 'pumps', 'pumping', 'breast', 'milk')),
]

_cache = {}


def _txt(v):
    if v is None:
        return ''
    if isinstance(v, (list, tuple, set)):
        return ' ; '.join(str(x) for x in v)
    return str(v)


def _has_pn(row, pn):
    try:
        v = row.get('PN', '')
        if isinstance(v, (list, tuple, set)):
            v = ';'.join(str(x) for x in v)
        return pn in str(v).upper()
    except Exception:
        return False


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    got = _cache.get(key)
    if got is not None:
        return got
    pn_u = str(pn).strip().upper()
    rows = []
    tokcount = {}
    for sid, row in sources.items():
        try:
            if not _has_pn(row, pn_u):
                continue
            title = _txt(row.get('Title'))
            content = _txt(row.get('Content'))
            ques = _txt(row.get('Questions'))
            tseq = seq(title)
            qseq = seq(ques)
            rows.append((sid,
                         set(tseq),
                         set(qseq),
                         set(seq(content[:2200])),
                         bigrams(tseq),
                         bigrams(qseq),
                         frozenset(re.findall(r'[a-z0-9]+', title.lower()))))
            for w in set(re.findall(r'[a-z]+', title.lower())):
                tokcount[w] = tokcount.get(w, 0) + 1
        except Exception:
            continue
    n = len(rows) or 1
    df = {}
    for r in rows:
        for w in r[1] | r[2] | r[3]:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1.0 + n / d) for w, d in df.items()}
    # weight a term by how much rarer it is than a term present in 40% of entries
    bias = math.log((1.0 + n) / (1.0 + 0.4 * n))
    if len(_cache) > 6:
        _cache.clear()
    _cache[key] = (rows, idf, bias, tokcount, n)
    return _cache[key]


def _guard_ok(low, tokcount, n):
    q = set(re.findall(r'[a-z]+', low.replace('water pump', ' ')))
    matched = 0
    for qwords, twords in GROUPS:
        if q & set(qwords):
            matched += 1
            if max([tokcount.get(w, 0) for w in twords] or [0]) >= 1:
                return True
    return matched == 0


# ---- retrieval -------------------------------------------------------------

def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources:
            return []
        raw = str(text)
        if not raw.strip():
            return []
        rows, idf, bias, tokcount, n = _index(pn, sources)
        if not rows:
            return []
        clean = strip_labels(raw)
        low = translate(clean).lower()
        if not _guard_ok(low, tokcount, n):
            return []

        qseq = seq(clean)
        qw = {}
        for w in set(qseq):
            v = idf.get(w)
            if v is None:
                continue
            e = v - bias
            if e > 0.04:
                qw[w] = e
        total = sum(qw.values()) or 1e-9
        qbig = bigrams(qseq)

        # explicit error / warning codes
        codes = _find_codes(clean)
        if codes:
            hits = []
            for sid, t, qs, c, tb, qbg, traw in rows:
                nm = 0
                nt = 0
                for code in codes:
                    if code in t:
                        nm += 2
                        nt += 1
                    elif code in qs or code in c:
                        nm += 1
                if nm:
                    s = sum(qw[w] for w in qw if w in t or w in qs) / total
                    hits.append((nm, nt, s, sid))
            if hits:
                hits.sort(key=lambda x: (-x[0], -x[1], -x[2]))
                best = hits[0][0]
                return [h[3] for h in hits if h[0] == best][:limit]
            if any(not _yearish(c) for c in codes):
                return []

        if not qw:
            return []

        scored = []
        for sid, t, qs, c, tb, qbg, traw in rows:
            m = 0.0
            nh = 0
            for w, wt in qw.items():
                if w in t:
                    m += wt
                    nh += 1
                elif w in qs:
                    m += 0.85 * wt
                    nh += 1
                elif w in c:
                    m += 0.45 * wt
                    nh += 1
            if m <= 0.0:
                continue
            cov = m / total
            if (tb and tb & qbig) or (qbg and qbg & qbig):
                cov *= 1.07
            if t:
                tm = sum(qw.get(w, 0.0) for w in t)
                tmass = 0.0
                for w in t:
                    v = idf.get(w, 0.0) - bias
                    tmass += (v if v > 0.0 else 0.0) + 0.2
                cov *= 0.92 + 0.16 * min(1.0, tm / (tmass or 1.0))
            scored.append((cov, sid, nh))
        if not scored:
            return []
        scored.sort(key=lambda x: -x[0])
        best = scored[0][0]
        second = scored[1][0] if len(scored) > 1 else 0.0
        if best < 0.10:
            return []
        if scored[0][2] < 2 and best < 0.16:
            return []
        if best < 0.14 and best < 1.35 * second:
            return []
        floor = max(0.55 * best, 0.09)
        out = [sid for s, sid, _nh in scored[:limit] if s >= floor]
        return out
    except Exception:
        return []
