"""Knowledge retrieval: find the entries for one product that answer a customer question.

Fields used: Title (strong), Questions (curated customer paraphrases, strong),
Content (weak, saturating). Only entries whose PN contains the requested product
are ever returned; an empty list is returned when nothing fits.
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
       'holder': 'tank', 'drains': 'drain', 'offline': 'offline'}

_MODEL = re.compile(r'[te]\d{4}[a-z0-9]*|s\d{3}')


def _plain(text):
    """Fold accents so that latin-script variants share tokens."""
    try:
        return ''.join(c for c in unicodedata.normalize('NFKD', text)
                       if not unicodedata.combining(c))
    except Exception:
        return text


def translate(text):
    for zh in _TKEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


def stem(w):
    if len(w) > 4 and w.endswith('ies'):
        w = w[:-3] + 'y'
    elif len(w) > 6 and w.endswith('ion'):
        w = w[:-3]
    elif len(w) > 5 and w.endswith('ing'):
        w = w[:-3]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 5 and w.endswith('ly'):
        w = w[:-2]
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


def seq(text):
    text = _plain(translate(text))
    out = []
    for t in re.findall(r'[a-z0-9]+', text.lower()):
        if _MODEL.fullmatch(t) or t in STOP:
            continue
        out.append(stem(t))
    return out


def terms(text):
    return set(seq(text))


def bigrams(s):
    return {frozenset((s[i], s[i + 1])) for i in range(len(s) - 1) if s[i] != s[i + 1]}


# device-type guard: query words -> title words that should be common in this product's titles
GROUPS = [
    (('camera', 'cameras', 'solocam', 'doorbell', 'cam'), ('camera', 'cameras', 'solocam', 'cam', 'doorbell')),
    (('vacuum', 'vacuums', 'sweeper', 'robovac', 'robot', 'mop', 'mops', 'mopping', 'carpet', 'carpets'),
     ('vacuum', 'vacuums', 'robot', 'omni', 'mop', 'mopping', 'sweeper')),
    (('pump', 'pumps', 'pumping', 'breast', 'milk', 'nipple', 'nipples', 'flange', 'lactation'),
     ('pump', 'pumps', 'pumping', 'breast', 'milk')),
]

_CODE_KW = re.compile(
    r'(?:error|fault|alert|warning|code|fehler\w*|foutcode|probleemcode|probleem\s*code|problem\s*code|'
    r'errcode|errorcode|错误码|故障码|报错|错误|errore|c[óo]digo|erreur|fehlercode)'
    r'\D{0,18}?(\d{4})(?!\d)', re.I)

_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    hit = _cache.get(key)
    if hit is not None:
        return hit
    rows = []
    tcount = {}
    for sid, row in sources.items():
        try:
            if pn not in str(row.get('PN', '')).split(';'):
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            questions = str(row.get('Questions', '') or '')
            tt = seq(title)
            qt = seq(questions)
            wmap = {}
            for w in tt:
                wmap[w] = 1.0
            for w in qt:
                if wmap.get(w, 0.0) < 0.85:
                    wmap[w] = 0.85
            for w in terms(content[:1500]):
                if w not in wmap:
                    wmap[w] = 0.30
            rows.append((sid, wmap, frozenset(tt), bigrams(tt)))
            for w in set(re.findall(r'[a-z]+', title.lower())):
                tcount[w] = tcount.get(w, 0) + 1
        except Exception:
            continue
    n = len(rows) or 1
    df = {}
    for r in rows:
        for w in r[1]:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1.0 + n / d) for w, d in df.items()}
    res = (rows, idf, tcount, n, math.log(1.0 + n))
    _cache.clear()
    _cache[key] = res
    return res


def _guard_factor(low, tcount, n):
    """Soften (never hard-block) scoring when the query names a foreign device type."""
    q = set(re.findall(r'[a-z]+', low.replace('water pump', ' ')))
    mentioned = False
    counts = []
    for qwords, twords in GROUPS:
        c = max([tcount.get(w, 0) for w in twords] or [0])
        counts.append(c)
        if q & set(qwords):
            mentioned = True
            if c >= 2:
                return 1.0
    if not mentioned:
        return 1.0
    if counts and max(counts) >= max(3, 0.15 * n):
        return 1.4
    return 1.0


def _codes(text):
    out = []
    for m in _CODE_KW.finditer(text):
        c = m.group(1)
        if c not in out:
            out.append(c)
    return out


def _bare_codes(text):
    out = []
    for c in re.findall(r'(?<![0-9A-Za-z])(\d{4})(?!\d)', text):
        if c not in out:
            out.append(c)
    return out


def _code_hits(pn, sources, codes):
    pats = [re.compile(r'(?<!\d)' + re.escape(c) + r'(?!\d)') for c in codes]
    title_hits = []
    other_hits = []
    for sid, row in sources.items():
        try:
            if pn not in str(row.get('PN', '')).split(';'):
                continue
            title = str(row.get('Title', '') or '')
            if any(p.search(title) for p in pats):
                title_hits.append(sid)
                continue
            rest = str(row.get('Questions', '') or '') + ' ' + str(row.get('Content', '') or '')
            if any(p.search(rest) for p in pats):
                other_hits.append(sid)
        except Exception:
            continue
    if title_hits:
        return title_hits
    return other_hits


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources:
            return []
        text = str(text)
        if not text.strip():
            return []
        rows, idf, tcount, n, unit = _index(pn, sources)
        if not rows:
            return []
        low = _plain(translate(text)).lower()

        # --- explicit error/fault codes are decisive when the KB knows them ---
        hits = None
        kw = _codes(text)
        if kw:
            hits = _code_hits(pn, sources, kw)
            if not hits:
                return []
        else:
            bare = _bare_codes(text)
            if bare:
                h = _code_hits(pn, sources, bare)
                if h:
                    hits = h
        hitset = set(hits) if hits else None

        qseq = seq(text)
        if not qseq:
            return (hits[:limit] if hits else [])
        q = {w for w in qseq if w in idf}
        if not q:
            return (hits[:limit] if hits else [])
        qb = bigrams(qseq)
        qidf = {w: idf[w] for w in q}
        guard = _guard_factor(low, tcount, n)

        scored = []
        for sid, wmap, _tset, tb in rows:
            tm = 0.0
            qm = 0.0
            cm = 0.0
            ntm = 0
            mx = 0.0
            for w, v in qidf.items():
                fw = wmap.get(w)
                if fw is None:
                    continue
                if v > mx:
                    mx = v
                if fw >= 1.0:
                    tm += v
                    ntm += 1
                elif fw >= 0.8:
                    qm += v
                else:
                    cm += v
            if not ntm and not qm and cm < 1.2:
                continue
            s = tm + 0.85 * qm + 2.2 * cm / (cm + 2.2)
            s *= 1.0 + 0.18 * (mx / unit)
            if qb and tb:
                s *= 1.0 + 0.06 * min(2, len(qb & tb))
            scored.append((s, sid, ntm))

        if not scored:
            return (hits[:limit] if hits else [])

        if hitset is not None:
            sub = [x for x in scored if x[1] in hitset]
            if not sub:
                return hits[:limit]
            sub.sort(key=lambda x: (-x[0], -x[2]))
            return [sid for _s, sid, _n in sub[:limit]]

        scored.sort(key=lambda x: (-x[0], -x[2]))
        best = scored[0][0]
        floor = 0.36 * unit * guard
        if best < floor:
            return []
        cut = max(floor, 0.45 * best)
        return [sid for s, sid, _n in scored if s >= cut][:limit]
    except Exception:
        return []
