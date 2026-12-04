"""Knowledge retrieval: find the entries for one product that answer a customer question."""

import re
import math
import unicodedata

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens doesn t don doesn do did has have had which who
whom solocam camera e25 e28 c20 s340 t2352 t2353 t2280 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many long act acts acting hold dont know mean means exactly actually says said show shows showing
shown display displays displaying report reports reported machine machines nothing anything everything own first held holds holding
turn turns turning'''.split())

TRANSLATIONS = {
    '固件': 'firmware', '更新': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise', '怪声': 'abnormal noise',
    '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory', '序列号': 'serial number',
    '不出水': 'no water', '烘干': 'dry drying', '续航': 'battery last', '充电座': 'charging dock base station',
    '充电桩': 'charging dock base station', '充电': 'charging', '无法开机': 'cannot power on', '连接': 'connect',
    '摄像头': 'camera', '模糊': 'blurry', '录像': 'recording', '录制': 'recording', '回充': 'return station',
    '错误码': 'error', '故障码': 'error', '故障': 'error fault', '报错': 'error', '清洗': 'clean', '清洁': 'clean',
    '自清洁': 'self cleaning', '消毒': 'sterilize', '自定义': 'custom', '吸乳节奏': 'pumping rhythm custom',
    '设置': 'set', '添加': 'adding add app', '二维码': 'qr code', '太阳能板': 'solar panel', '太阳能': 'solar',
    '电池': 'battery', '吸力': 'suction', '拖地': 'mopping mop', '拖布': 'mop', '拖完': 'after mopping',
    '水痕': 'streaks', '条纹': 'streaks', '地毯': 'carpet', '边刷': 'side brush', '滚刷': 'roller brush',
    '滚筒': 'roller', '吸奶器': 'pump', '加热': 'heating', '乳头': 'nipples', '弹性': 'elastic',
    '语音助手': 'voice assistant', '语音': 'voice', '第三方': '3rd-party smart home', '通知': 'notifications',
    '推送': 'notifications', '熟人': 'familiar face', '存储卡': 'memory card', '内存卡': 'memory card',
    '墙边': 'walls corners', '墙角': 'walls corners', '角落': 'corners', '基站': 'base station', '集尘袋': 'dust bag',
    '卡住': 'trapped', '被困': 'trapped', '脏': 'dirty', '脏水': 'dirty water', '吸尘': 'vacuums',
    '差别': 'difference', '区别': 'difference', '全天': '24/7 continuous', '连续录': 'continuous recording',
    '一直录像': 'continuous recording', '一直': 'continuous', '手机': 'app', '倒计时': 'countdown',
    '通信': 'communication', '通讯': 'communication', '水箱': 'water tank', '不工作': 'stop working completely',
    '续': 'last', '多久': 'how long', '能用多久': 'battery last', '能用': 'last use', '使用时间': 'last',
    '按键': 'button', '同时按': 'button', '无法': 'cannot', '失败': 'fails', '声音': 'audio noise',
    '清扫': 'cleaning', '打扫': 'cleaning', '扫地机': 'vacuum', '吸不干净': 'poor cleaning weak suction',
    '漏扫': 'poor cleaning', '地板': 'floor', '地面': 'floor', '指示灯': 'indicator light',
    '喇叭口': 'flange', '接触点': 'contact point', '夜视': 'night vision', '夜间': 'night', '晚上': 'night',
    '画面': 'image', '保险': 'insurance', '柜子': 'cabinet', '只吸尘': 'vacuum only', '厚地毯': 'carpet',
    '离线': 'offline', '重新连': 'reconnect connect', '连不上': 'connect fail', '连不回去': 'reconnect',
    '断 disconnected': 'disconnect', '断开': 'disconnect', '上网': 'wifi', '分辨': 'recognize', '识别': 'recognize',
    '一边': 'while', '电量': 'battery level', '异常': 'abnormal', '传感器': 'sensor', '保养': 'maintenance',
    '耗材': 'accessories', '清洁液': 'cleaning solution', '购买': 'buy purchase', '价格': 'price',
    '保修': 'warranty', '退货': 'return refund', '曲线': 'curve', '节奏': 'rhythm',
    '过充': 'overcharge battery protection', '保护': 'protection', '烫': 'burn hot', '皮肤': 'skin',
    '断电': 'power off', '删除': 'deleted', '删掉': 'deleted', '开机': 'power on', '关机': 'power off',
    '闪': 'flashing', '红色': 'red', '日志': 'log', '升级': 'update upgrade', '洗拖布': 'mop washing',
    '撞': 'collide bump', '障碍': 'obstacles', '障碍物': 'obstacles', '出水': 'water', '水泵': 'water pump',
    '安装': 'install', '耗电': 'battery power', '功能': 'feature', '怎么用': 'how use', '怎么开': 'how turn on',
    '开启': 'turn on', '关闭': 'turn off', '卡顿': 'lag', '不亮': 'not light', '没反应': 'no response',
    '不动': 'not moving', '过热': 'overheat', '发烫': 'hot burn', '吵': 'noise loud', '嗡嗡': 'noise',
    '缺水': 'insufficient water', '顽固': 'stubborn', '污渍': 'stains', '出奶': 'milk output',
    '奶量': 'milk output', '不出奶': 'no milk output', '吸不出': 'no suction milk output', '奶': 'milk',
    '往下掉': 'drain dropping', '掉电': 'drain', '完全': 'completely', '突然': 'suddenly', '次数': 'sessions',
    '坏了': 'broken', '破裂': 'broke', '裂': 'broke', '湿漉漉': 'wet damp', '潮湿': 'damp wet', '湿': 'wet',
    '干不透': 'not dry', '不干': 'not dry', '不够干': 'not dry', '发霉': 'musty mold', '霉味': 'musty smell',
    '臭味': 'smell odor', '异味': 'smell odor', '味道': 'smell', '分享': 'share', '家人': 'family',
    '家里人': 'family', '一起用': 'share use', '积水': 'excessive water standing water',
    '瓷砖': 'tile', '周围': 'around', '座子': 'base station', '分辨率': 'resolution',
    '不稳定': 'unstable', '忽高忽低': 'unstable fluctuating', '未清洁': 'not cleaning', '没洗': 'not cleaned',
    '扫到': 'cleaning', '4k': '4k', '4K': '4k',
}
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {
    'charg': 'charg', 'charge': 'charg', 'drain': 'drain', 'fail': 'fail', 'stuck': 'trapped', 'trap': 'trapped',
    'communicat': 'communication', 'qr': 'qr', 'abnormal': 'abnormal', 'dirty': 'dirty', 'streak': 'streaks',
    'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa', 'power': 'power', 'weak': 'weak',
    'warm': 'heat', 'warming': 'heat', 'heat': 'heat', 'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty',
    'filthy': 'dirty', 'anomaly': 'abnormal', 'anomalies': 'abnormal', 'anomalous': 'abnormal',
    'abnormality': 'abnormal', 'insur': 'insurance', 'insurance': 'insurance', 'cabinet': 'cabinet',
    'furniture': 'cabinet', 'dark': 'night', 'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet',
    'carpets': 'carpet', 'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last',
    'upgrad': 'updat', 'upgrade': 'updat', 'delet': 'deleted', 'bump': 'collide', 'collid': 'collide',
    'collide': 'collide', 'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge', 'overcharge': 'overcharge',
    'rhythm': 'rhythm', 'exception': 'abnormal', 'hotter': 'burn', 'died': 'stop', 'dead': 'stop',
    'broken': 'broke', 'cracked': 'broke', 'crack': 'broke', 'holder': 'tank', 'drains': 'drain',
    'offline': 'offline', 'disappear': 'deleted', 'disappeared': 'deleted', 'disappearing': 'deleted',
    'vanish': 'deleted', 'vanished': 'deleted', 'vansh': 'deleted', 'eras': 'deleted', 'erase': 'deleted',
    'gone': 'deleted', 'reconnect': 'reconnect', 'reconnecting': 'reconnect', 'reconnected': 'reconnect',
    'disconnect': 'disconnect', 'disconnected': 'disconnect', 'disconnecting': 'disconnect',
    'connection': 'connect', 'connectivity': 'connect', 'share': 'shar', 'shar': 'shar',
    'shared': 'shar', 'sharing': 'shar', 'member': 'member', 'members': 'member',
    'odor': 'smell', 'odour': 'smell', 'odors': 'smell', 'odours': 'smell', 'smelly': 'smell',
    'scent': 'smell', 'stink': 'smell', 'stinks': 'smell', 'musty': 'musty', 'moldy': 'musty',
    'mouldy': 'musty', 'mold': 'musty', 'mould': 'musty', 'mildew': 'musty', 'damp': 'wet',
    'moist': 'wet', 'wet': 'wet', 'dri': 'dry', 'dry': 'dry', 'drying': 'dry',
    'flow': 'output', 'flows': 'output', 'output': 'output', 'unstable': 'unstabl',
    'fluctuat': 'unstabl', 'vary': 'unstabl', 'vari': 'unstabl', 'nonstop': 'continuous',
    'bas': 'station', 'base': 'station', 'homebas': 'station', 'homebase': 'station', 'hub': 'station',
    'station': 'station', 'tile': 'til', 'floor': 'floor', 'excessiv': 'excessiv', 'lot': 'excessiv',
    'lots': 'excessiv', 'barely': 'littl', 'hardly': 'littl', 'scarce': 'littl', 'scarc': 'littl',
    'tiny': 'littl', 'minimal': 'littl', 'little': 'littl', 'clip': 'record', 'clips': 'record',
    'video': 'record', 'videos': 'record', 'vid': 'record', 'footage': 'record', 'footag': 'record',
    'firmware': 'firmware', 'updat': 'updat', 'continuous': 'continuous',
}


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
    if text is None:
        return ''
    text = unicodedata.normalize('NFKC', str(text))
    text = re.sub(r'\b24/7\b', ' continuous ', text, flags=re.I)
    text = re.sub(r'\bnon[-\s]?stop\b', ' continuous ', text, flags=re.I)
    text = re.sub(r'\b(?:turn|switch|power)\s+on\b', ' power on ', text, flags=re.I)
    text = re.sub(r'\b(?:turn|switch|power)\s+off\b', ' power off ', text, flags=re.I)
    text = re.sub(r'\bup and down\b', ' unstable ', text, flags=re.I)
    text = re.sub(r'\bhome\s*hub\b', ' homebase ', text, flags=re.I)
    text = re.sub(r'\bhome\s*base\b', ' homebase ', text, flags=re.I)
    text = re.sub(r"\bcan't\b", ' cannot ', text, flags=re.I)
    text = re.sub(r'\bcannot\b', ' can not ', text, flags=re.I)
    text = text.replace("n't", ' not ')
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


def _qtext(v):
    if v is None:
        return ''
    if isinstance(v, (list, tuple, set)):
        return ' '.join(str(x) for x in v)
    return str(v)


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]

    rows = []
    tokcount = {}
    for sid, row in sources.items():
        try:
            pnfield = str(row.get('PN', '') or '')
            pset = {p.strip() for p in pnfield.split(';') if p.strip()}
            if pn not in pset:
                continue

            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            questions = _qtext(row.get('Questions'))

            ts = seq(title)
            cs = seq(content[:2200])
            qs = seq(questions)

            tset = set(ts)
            cset = set(cs)
            qset = set(qs)

            traw = frozenset(re.findall(r'[a-z0-9]+', translate(title).lower()))
            blob = (title + ' ' + content + ' ' + questions).lower()

            rows.append((sid, tset, cset, qset, bigrams(ts), bigrams(qs), traw, blob))

            for w in set(re.findall(r'[a-z]+', title.lower())):
                tokcount[w] = tokcount.get(w, 0) + 1
        except Exception:
            continue

    n = len(rows) or 1
    df = {}
    for r in rows:
        for w in r[1] | r[2] | r[3]:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + n / d) for w, d in df.items()}

    if len(_cache) > 12:
        _cache.clear()
    _cache[key] = (rows, idf, tokcount, n)
    return _cache[key]


def _guard_ok(low, tokcount, n):
    q = set(re.findall(r'[a-z]+', low.replace('water pump', ' ')))
    matched = 0
    for qwords, twords in GROUPS:
        if q & set(qwords):
            matched += 1
            cnt = max([tokcount.get(w, 0) for w in twords] or [0])
            if cnt >= min(2, n) and cnt >= 0.08 * n:
                return True
    return matched == 0


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip() or limit <= 0:
            return []

        pn = str(pn)
        orig = unicodedata.normalize('NFKC', str(text))
        low = translate(orig).lower()

        rows, idf, tokcount, n = _index(pn, sources)
        if not rows:
            return []
        if not _guard_ok(low, tokcount, n):
            return []

        codes = re.findall(
            r'(?:错误码|故障码|error(?: code)?|alert|warning|Fehlercode|Probleemcode|Problem Code)\s*[:：]?\s*(\d{4})(?!\d)',
            orig, re.I)
        bare = re.findall(r'(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9])', orig)
        cands = codes if codes else bare

        if cands:
            hit_ids = set()
            for r in rows:
                sid, blob = r[0], r[7]
                for b in cands:
                    if re.search(r'(?<![A-Za-z0-9])' + re.escape(b) + r'(?![A-Za-z0-9])', blob, re.I):
                        hit_ids.add(sid)
                        break
            if hit_ids:
                rows = [r for r in rows if r[0] in hit_ids]
            else:
                return []

        qseq = seq(orig)
        query = set(qseq)
        qb = bigrams(qseq)
        q = {w for w in query if w in idf}
        if not q:
            return []

        total = sum(idf[w] for w in q) or 1e-9
        qraw = set(re.findall(r'[a-z0-9]+', low))
        pn_low = pn.lower()

        scored = []
        for sid, tset, cset, qset, tb, qbt, traw, _blob in rows:
            tm = q & tset
            qm = q & qset
            cm = q & cset
            matched = tm | qm | cm
            if not matched:
                continue

            tm_s = sum(idf[w] for w in tm)
            qm_s = sum(idf[w] for w in qm)
            cm_s = sum(idf[w] for w in cm)
            matched_s = sum(idf[w] for w in matched)
            cov = matched_s / total

            if cov < 0.07 and not tm:
                continue

            field_score = 1.0 * tm_s + 1.35 * qm_s + 0.34 * cm_s

            tsum = sum(idf[w] for w in tset) or 1e-9
            qsum = sum(idf[w] for w in qset) or 1e-9
            prec = max(tm_s / tsum, qm_s / qsum)

            score = field_score
            score *= 1 + 0.20 * min(1.0, tm_s / total)
            score *= 1 + 0.18 * min(1.0, qm_s / total)
            score *= 1 + 0.12 * min(3, len(qb & tb) + len(qb & qbt))
            score *= 0.65 + 0.35 * prec

            if pn_low in traw:
                score *= 1.12

            if traw:
                exact_ratio = len(qraw & traw) / max(1, len(traw))
                score *= 1 + 0.10 * exact_ratio

            scored.append((score, cov, sid, len(tm | qm), tm_s, qm_s))

        if not scored:
            return []

        scored.sort(key=lambda x: (-x[0], -x[1], -x[2]))
        best_score, best_cov, _sid, best_evidence, best_tm, best_qm = scored[0]

        if best_cov < 0.12:
            if not (best_evidence >= 1 and best_cov >= 0.08 and len(q) <= 3):
                return []

        if best_tm == 0 and best_qm == 0 and (best_evidence < 3 or best_cov < 0.30):
            return []

        floor = max(0.08, 0.55 * best_score)
        cov_floor = max(0.06, 0.45 * best_cov)
        out = []
        for sc, cov, sid, _ev, _tm, _qm in scored[:limit]:
            if sc >= floor and cov >= cov_floor:
                out.append(sid)
        return out

    except Exception:
        return []
