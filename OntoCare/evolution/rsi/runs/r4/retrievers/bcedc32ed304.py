"""Knowledge retrieval: find the entries for one product that answer a customer question.

Indexes Title, Content and Questions (offline customer paraphrases), scores
weighted term coverage per query clause, and only returns ids whose PN matches.
"""
import re
import math
import unicodedata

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
       'holder': 'tank', 'drains': 'drain', 'offline': 'offline', 'homebas': 'base'}

_NEG_CJK = set('不没无未别勿')
_NEG_EN = frozenset(('not', 'no', 'never', 'without', 'none', 'nor', 'cannot'))


def _norm(text):
    try:
        return unicodedata.normalize('NFKC', str(text))
    except Exception:
        return str(text)


def translate(text):
    for zh in _TKEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


def _stem1(w):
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
    return w


def stem(w):
    for _ in range(3):
        nw = _stem1(w)
        if nw == w:
            break
        w = nw
    return SYN.get(w, w)


_MODEL = re.compile(r'[a-z]{1,2}\d{2,4}[a-z0-9]*|\d{4}[a-z]+')
_CODE = re.compile(r'(?<![A-Za-z0-9])(\d{3,4})(?![A-Za-z0-9])')
_SPLIT = re.compile(r'[。！？!?;；\n]+|[.](?=\s)|[,，]\s*')


def _tseq(text):
    text = translate(_norm(text).lower())
    out = []
    for t in re.findall(r'[a-z0-9]+', text):
        if _MODEL.fullmatch(t) or t in STOP:
            continue
        out.append(stem(t))
    return out


def bigrams(seq):
    return {frozenset((seq[i], seq[i + 1])) for i in range(len(seq) - 1) if seq[i] != seq[i + 1]}


def _clauses(text):
    parts = _SPLIT.split(_norm(text))
    return [p.strip() for p in parts if p and p.strip()]


def _codes(text):
    return set(_CODE.findall(_norm(text)))


GROUPS = [
    (('camera', 'cameras', 'cam', 'doorbell', 'cameras', 'video', 'footage'),
     ('camera', 'cameras', 'cam', 'solocam', 'doorbell')),
    (('vacuum', 'vacuums', 'sweeper', 'robovac', 'robot', 'mop', 'mops', 'mopping', 'carpet', 'carpets',
      'floor', 'floors', 'cleaner'),
     ('vacuum', 'vacuums', 'robot', 'omni', 'mop', 'mopping', 'sweeper', 'cleaner')),
    (('pump', 'pumps', 'pumping', 'breast', 'milk', 'nipple', 'nipples', 'flange', 'lactation'),
     ('pump', 'pumps', 'pumping', 'breast', 'milk')),
]

_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    hit = _cache.get(key)
    if hit is not None:
        return hit
    rows = []
    tokcount = {}
    groupcnt = [0] * len(GROUPS)
    for sid, row in sources.items():
        try:
            pns = [p.strip() for p in str(row.get('PN', '')).split(';')]
            if pn not in pns:
                continue
            title = _norm(row.get('Title', '') or '')
            content = _norm(row.get('Content', '') or '')
            questions = _norm(row.get('Questions', '') or '')
        except Exception:
            continue
        short = content[:2200]
        tt = _tseq(title)
        qt = _tseq(questions)
        ct = _tseq(short)
        raw = frozenset(re.findall(r'[a-z0-9]+', title.lower()))
        codes = set(_CODE.findall(title)) | set(_CODE.findall(questions)) | set(_CODE.findall(short))
        rows.append((sid, set(tt), set(qt), set(ct), bigrams(tt), bigrams(qt), raw, codes))
        title_words = set(re.findall(r'[a-z]+', title.lower()))
        for w in title_words:
            tokcount[w] = tokcount.get(w, 0) + 1
        for gi, (_qw, twords) in enumerate(GROUPS):
            if title_words & set(twords):
                groupcnt[gi] += 1
    n = len(rows) or 1
    df = {}
    for r in rows:
        for w in r[1] | r[2] | r[3]:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    out = (rows, idf, tokcount, groupcnt, n)
    _cache.clear()
    _cache[key] = out
    return out


def _guard_ok(text, tokcount, groupcnt, n):
    """Only reject when the query clearly names another product line's device."""
    low = translate(_norm(text).lower())
    words = set(re.findall(r'[a-z]+', low))
    matched = [gi for gi, (qwords, _t) in enumerate(GROUPS) if words & set(qwords)]
    if not matched or n < 3:
        return True
    if any(groupcnt[gi] >= 2 for gi in matched):
        return True
    if any(groupcnt[gi] >= 2 for gi in range(len(GROUPS)) if gi not in matched):
        return False
    return True


def _qweights(clause):
    """Return {term: weight} and the ordered term sequence, honouring negations."""
    tr = translate(_norm(clause).lower())
    tr = re.sub(r"n['\u2019]t\b", ' not ', tr)
    qw = {}
    seq = []
    neg = 0
    last = 0
    for m in re.finditer(r'[a-z0-9]+', tr):
        gap = tr[last:m.start()]
        last = m.end()
        if any(ch in _NEG_CJK for ch in gap):
            neg = 3
        if any(g in _NEG_EN for g in re.findall(r'[a-z]+', gap)):
            neg = 3
        w = m.group(0)
        if w in _NEG_EN:
            neg = 3
            continue
        isneg = neg > 0
        if neg > 0:
            neg -= 1
        if _MODEL.fullmatch(w) or w in STOP:
            continue
        s = stem(w)
        seq.append(s)
        wt = 0.55 if isneg else 1.0
        if wt > qw.get(s, 0.0):
            qw[s] = wt
    counts = {}
    for t in seq:
        counts[t] = counts.get(t, 0) + 1
    for t, c in counts.items():
        if c > 1 and t in qw:
            qw[t] *= 1 + 0.25 * min(3, c - 1)
    return qw, seq


def _score(row, qw, qbig, idf, mx):
    sid, tt, qt, ct, tb, qb, raw, codes = row
    gt = gq = gc = 0.0
    nt = nq = 0
    for w, wt in qw.items():
        iw = idf.get(w, mx) * wt
        if w in tt:
            gt += iw
            nt += 1
        elif w in qt:
            gq += iw
            nq += 1
        elif w in ct:
            gc += iw
    gain = gt + 0.85 * gq + 0.35 * gc
    if gain <= 0:
        return None
    total = sum(idf.get(w, mx) * wt for w, wt in qw.items()) or 1e-9
    cov = gain / total
    unmatched = sum(idf.get(w, mx) for w in tt if w not in qw)
    prec = gt / (gt + 0.3 * unmatched + 1e-9)
    nb = len(qbig & (tb | qb))
    score = cov * (0.7 + 0.3 * prec) * (1 + 0.08 * min(3, nb))
    return score, nt, nq


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources:
            return []
        text = str(text)
        if not text.strip():
            return []
        rows, idf, tokcount, groupcnt, n = _index(pn, sources)
        if not rows:
            return []
        if not _guard_ok(text, tokcount, groupcnt, n):
            return []

        mx = math.log(1 + n) + 0.5

        codes = _codes(text)
        if codes:
            subset = [r for r in rows if codes & r[7]]
            if subset:
                rows = subset

        clause_qs = []
        for cl in _clauses(text):
            qw, seq = _qweights(cl)
            if qw:
                clause_qs.append((qw, seq))
        clause_qs = clause_qs[:6]
        if not clause_qs:
            return []

        best = {}
        for i, (qw, seq) in enumerate(clause_qs):
            wgt = max(0.5, 1.0 - 0.15 * i)
            qbig = bigrams(seq)
            for row in rows:
                res = _score(row, qw, qbig, idf, mx)
                if res is None:
                    continue
                s = res[0] * wgt
                cur = best.get(row[0])
                if cur is None or s > cur[0]:
                    best[row[0]] = (s, res[1], res[2])

        if not best:
            return []
        scored = sorted(((v[0], k, v[1], v[2]) for k, v in best.items()), key=lambda x: -x[0])
        top = scored[0][0]
        if top < 0.13:
            return []
        if top < 0.22 and len(scored) > 1 and top < 1.3 * scored[1][0]:
            return []
        cut = max(0.12, 0.6 * top)
        return [sid for s, sid, _t, _q in scored[:limit] if s >= cut]
    except Exception:
        return []
