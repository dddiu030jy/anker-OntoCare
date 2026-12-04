"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('what should i do if my the a an is are it to for of on with and or this that eufy pro omni robot vacuum breast pump anker please how does can s1 t2080 t8d04 why when be have has had was were am in at as by from but not no so me we you your there then than just get got keep keeps still even any one its into out up about too also would could will after before while which who whom do did done won t don doesn isn phone'.split())

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '升级': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise', '很吵': 'noise', '吵': 'noise',
 '嗡嗡': 'noise', '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset', '序列号': 'serial number',
 '不出水': 'water', '出水': 'water', '烘干': 'dry', '续航': 'battery last', '电池': 'battery', '充电': 'charging',
 '充不了电': 'unable charging', '无法开机': 'power', '开机': 'power', '连接': 'connect', '连不上': 'connect', '连不回': 'connect reconnect', '摄像头': 'camera', '模糊': 'blurry',
 '录像': 'recording', '回充': 'return station', '错误码': 'error', '清洗': 'clean', '消毒': 'sterilize',
 '自定义': 'custom', '吸乳节奏': 'rhythm', '节奏': 'rhythm', '设置': 'set', '保险': 'insurance', '报销': 'insurance',
 '地毯': 'carpet', '拖布': 'mop', '拖地': 'mop', '拖把': 'mop', '吸尘': 'vacuum', '水箱': 'water tank',
 '缺水': 'insufficient water', '清水': 'clean water', '脏水': 'dirty water', '脏': 'dirty', '喇叭罩': 'flange', '喇叭口': 'flange',
 '尺寸': 'size', '太阳能': 'solar', '删': 'delete', '删除': 'delete', '断电': 'power off', '断开': 'disconnect',
 '通知': 'notification', '出奶': 'milk output', '吸不出': 'little no milk', '奶': 'milk', '吸奶': 'milk',
 '保存': 'save', '最多': 'maximum', '碰撞': 'collide', '撞': 'collide', '障碍': 'obstacle', '卡住': 'stuck',
 '集尘': 'dust collection', '尘袋': 'dust bag', '已满': 'full', '边刷': 'side brush', '滚刷': 'roller brush',
 '滚筒': 'roller', '自清洁': 'self-cleaning', '语音': 'voice', '提示': 'alert', '分辨': 'recognize', '识别': 'recognize',
 '加热': 'heating', '温度': 'temperature', '防水': 'waterproof', '存储': 'memory card', '内存卡': 'memory card',
 '家人': 'familiar face', '人脸': 'face', '添加': 'add', '扫码': 'qr code', '二维码': 'qr code', '应用': 'app',
 '无法': 'cannot', '不能': 'cannot', '怎么办': '', '怎么': '', '吸力': 'suction', '划痕': 'scratch', '污渍': 'stain',
 '水痕': 'streak stain mopping marks', '痕迹': 'marks', '激光': 'laser', '传感器': 'sensor', '夜视': 'night vision',
 '分辨率': 'resolution', '网络': 'wifi', '信号': 'signal', '重启': 'restart', '电机': 'motor', '马达': 'motor',
 '发霉': 'smell', '臭味': 'smell', '异味': 'smell', '味道': 'smell', '潮湿': 'damp',
 '清洁液': 'cleaning solution', '清洗液': 'cleaning solution', '离线': 'offline', '弹性': 'elastic', '乳头': 'nipple',
 '倒计时': 'countdown', '基站': 'base station', '通讯': 'communication', '通信': 'communication', '便携': 'portable',
 '变弱': 'weak', '很差': 'poor', '灯': 'light', '不亮': 'light', '没反应': 'stopped working', '按键': 'button control',
 '助手': 'voice assistant alexa google', '画质': 'quality', '过充': 'overcharge', '充电盒': 'charging case',
 '异常': 'exception error', '报错': 'error', '添加不上': 'add fail', '家庭中心': 'homebase', '漏掉': 'misses', '漏扫': 'misses',
 '不干净': 'poor', '日志': 'log', '左轮': 'wheel', '轮': 'wheel', '保修': 'warranty',
 '分享': 'share', '积水': 'excessive water', '墙角': 'walls corners', '边缘': 'corners',
 '老是': '', '一直': '',
}

SYN = {
 'noisy': 'noise', 'loud': 'noise', 'louder': 'noise', 'sound': 'noise', 'sounds': 'noise', 'buzzing': 'noise',
 'wifi': 'wifi', 'wi': 'wifi', 'fi': 'wifi', 'internet': 'wifi', 'network': 'wifi',
 'mopping': 'mop', 'mops': 'mop', 'pad': 'mop', 'cracked': 'broke', 'broken': 'broke', 'break': 'broke',
 'insure': 'insurance', 'hsa': 'insurance', 'fsa': 'insurance', 'reimburse': 'insurance',
 'dropped': 'disconnect', 'disconnected': 'disconnect', 'reconnect': 'connect', 'pairing': 'connect', 'pair': 'connect',
 'deleted': 'delete', 'removed': 'delete', 'erased': 'delete', 'disappearing': 'delete', 'disappear': 'delete', 'disappeared': 'delete',
 'dock': 'station', 'base': 'station', 'hub': 'homebase',
 'homebase': 'homebase', 'cam': 'camera', 'video': 'recording', 'records': 'recording', 'record': 'recording',
 'recordings': 'recording', 'footage': 'recording',
 'clip': 'recording', 'clips': 'recording', 'alerts': 'notification', 'alert': 'notification', 'notifications': 'notification',
 'sd': 'memory', 'card': 'memory', 'streaks': 'streak', 'stains': 'stain', 'hardly': 'little', 'barely': 'little', 'factory': 'reset',
 'bumps': 'collide', 'bump': 'collide', 'collides': 'collide', 'hits': 'collide', 'ignore': 'ignore',
 'tray': 'tank', 'container': 'tank', 'holder': 'tank', 'last': 'last', 'lasts': 'last', 'long': 'last',
 'carpets': 'carpet', 'rug': 'carpet', 'rugs': 'carpet', 'drying': 'dry', 'dries': 'dry', 'dried': 'dry',
 'charge': 'charging', 'charges': 'charging', 'charged': 'charging', 'milk': 'milk', 'output': 'output',
 'scan': 'qr', 'qr': 'qr', 'unstable': 'unstable', 'size': 'size', 'sizes': 'size',
 'gunk': 'dirty', 'grimy': 'dirty', 'filthy': 'dirty', 'grime': 'dirty', 'dirt': 'dirty',
 'died': 'stopped', 'dead': 'stopped', 'unresponsive': 'stopped', 'offline': 'offline',
 'smells': 'smell', 'smelly': 'smell', 'odor': 'smell', 'odour': 'smell', 'stinks': 'smell', 'musty': 'smell',
 'dim': 'dark', 'weak': 'weak', 'cleaner': 'solution', 'detergent': 'solution',
 'communicate': 'communication', 'communicating': 'communication',
 'fluctuating': 'unstable', 'inconsistent': 'unstable', 'stretchy': 'elastic', 'stretch': 'elastic',
 'warming': 'heating', 'warm': 'heating', 'heat': 'heating', 'heater': 'heating',
 'anomaly': 'exception', 'abnormal': 'exception', 'fault': 'error', 'faulty': 'error',
 'upgrade': 'update', 'upgrading': 'update', 'upgrades': 'update', 'updating': 'update',
 'shutting': 'power', 'missing': 'misses', 'missed': 'misses', 'miss': 'misses', 'skips': 'misses', 'skipping': 'misses',
 'adding': 'add', 'added': 'add', 'shows': 'show',
 'recognition': 'recognize', 'recognizing': 'recognize', 'recognise': 'recognize', 'recognising': 'recognize',
 'recognizes': 'recognize', 'recognized': 'recognize', 'faces': 'face',
 'buttons': 'control', 'button': 'control', 'sharing': 'share', 'shared': 'share',
 'excess': 'excessive', 'puddles': 'excessive', 'puddle': 'excessive',
}

# category cues applied to raw text
PUMP_RE = re.compile(r'breast|吸奶|乳|奶|nipple|milk|lactat|flange|喇叭')
CAM_LOOSE_RE = re.compile(r'camera|摄像头|solocam|eufycam|4k|footage|night vision|夜视|homebase|家庭中心')
CAM_STRICT_RE = re.compile(r'security cam|摄像头|solocam|eufycam|4k|footage')
VAC_RE = re.compile(r'vacuum|mop|扫地|扫拖|拖地|拖布|拖把|dust bag|尘袋|robot|wheel|carpet|地毯|机器人|suction cup|dust bin|side brush|边刷|滚刷|base station|基站|dirty water|脏水')


def _stem(w):
    if w in SYN:
        return SYN[w]
    if len(w) > 4 and w.endswith('ing'):
        w = w[:-3]
    elif len(w) > 3 and w.endswith('ed'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    return SYN.get(w, w)


_ZH_KEYS = sorted(TRANSLATIONS, key=len, reverse=True)


def terms(text):
    for zh in _ZH_KEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    toks = re.findall(r'[a-z0-9]+', text.lower())
    out = set()
    for t in toks:
        if t in STOP:
            continue
        if re.fullmatch(r'[te]\d{4}[a-z0-9]*', t):
            continue
        s = _stem(t)
        if s and s not in STOP and len(s) > 1:
            out.add(s)
    return out


_CACHE = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _CACHE:
        return _CACHE[key]
    docs = []
    df = {}
    cat = {'pump': 0, 'cam': 0, 'vac': 0}
    for sid, row in sources.items():
        if pn not in row['PN'].split(';'):
            continue
        tt = terms(row['Title'])
        ct = terms(row['Content'][:600]) - tt
        docs.append((sid, row['Title'], tt, ct))
        tl = row['Title'].lower()
        if PUMP_RE.search(tl):
            cat['pump'] += 1
        if CAM_LOOSE_RE.search(tl):
            cat['cam'] += 1
        if VAC_RE.search(tl) or 'station' in tl or 'omni' in tl:
            cat['vac'] += 1
        for t in tt | ct:
            df[t] = df.get(t, 0) + 1
    n = max(len(docs), 1)
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    pcat = max(cat, key=lambda k: cat[k]) if docs and max(cat.values()) > 0 else None
    if len(_CACHE) > 20:
        _CACHE.clear()
    _CACHE[key] = (docs, idf, pcat)
    return docs, idf, pcat


CODE_RE = re.compile(r'(?<![A-Za-z0-9])(\d{4}|[A-Za-z]{1,2}\d[A-Za-z0-9]{1,2})(?![A-Za-z0-9])')


def _query_cats(text):
    low = text.lower()
    cats = set()
    if PUMP_RE.search(low):
        cats.add('pump')
    if CAM_STRICT_RE.search(low):
        cats.add('cam')
    if VAC_RE.search(low):
        cats.add('vac')
    return cats


def retrieve(pn, text, sources, limit=3):
    docs, idf, pcat = _index(pn, sources)
    if not docs:
        return []
    qc = _query_cats(text)
    if pcat and qc and pcat not in qc:
        return []
    codes = set()
    for m in CODE_RE.finditer(text):
        c = m.group(1)
        if re.fullmatch(r'[teTE]\d{4}', c):
            continue
        if re.fullmatch(r'\d{4}', c) or re.search(r'\d', c) and re.search(r'[A-Za-z]', c) and not re.fullmatch(r'[teTE]\d.*', c):
            codes.add(c.upper())
    if codes:
        hits = []
        for sid, title, tt, ct in docs:
            tu = title.upper()
            if any(re.search(r'(?<![A-Z0-9])' + re.escape(c) + r'(?![A-Z0-9])', tu) for c in codes):
                hits.append(sid)
        if hits:
            return hits[:limit]
    q = terms(text)
    if not q:
        return []
    qw = {t: idf.get(t, 0.0) for t in q}
    total = sum(qw.values())
    if total <= 0:
        return []
    scored = []
    for sid, title, tt, ct in docs:
        mt = [t for t in q if t in tt]
        mc = [t for t in q if t in ct]
        if not mt and len(mc) < 2:
            continue
        s_title = sum(qw[t] for t in mt)
        s_cont = sum(qw[t] for t in mc) * .35
        cover = (s_title + s_cont) / total
        tcover = s_title / (sum(idf.get(t, 0) for t in tt) or 1)
        score = cover * .7 + tcover * .3
        if len(mt) + len(mc) < 2 and cover < .6:
            continue
        scored.append((score, cover, sid))
    if not scored:
        return []
    scored.sort(reverse=True)
    best = scored[0]
    if best[0] < .2 or best[1] < .25:
        return []
    return [sid for sc, cv, sid in scored if sc >= best[0] * .82][:limit]
