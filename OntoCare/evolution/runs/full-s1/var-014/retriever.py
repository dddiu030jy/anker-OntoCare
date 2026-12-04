"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this that these those
eufy pro omni robot vacuum breast pump anker please how does can s1 t2080 t8d04 when why will be in at by
from as have has had not no am was were we you your me get got there then than so but about any some
keeps keep still just really seem seems why which who whom whose where also very too out up down into
solocam s340 camera cameras e25 e28 c20 s4 t8170 t2352 t2353 t2280 t2071 problem issue issues work works
working use using used one two need want like help they them its do doing done even only instead
anymore suddenly always never ever much many more most make made over after before while does did
people know someone own their properly proper anything everything'''.split())

MODEL_CODES = {'E25', 'E28', 'C20', 'S1', 'S4', 'X10', 'S340'}

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '升级': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise',
 '声音': 'noise', '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory',
 '序列号': 'serial number', '不出水': 'no water', '烘干': 'drying', '续航': 'battery last',
 '电池': 'battery', '能用多久': 'last long', '用多久': 'last long', '充电': 'charging',
 '无法开机': 'cannot power on', '开机': 'power on', '连接': 'connect', '连不上': 'connect',
 '摄像头': 'camera', '模糊': 'blurry', '录像': 'recording', '录制': 'recording', '回充': 'return station',
 '错误码': 'error', '清洗': 'clean', '清洁液': 'cleaning solution', '清洁': 'clean', '消毒': 'sterilize',
 '自定义': 'custom',
 '吸乳节奏': 'pumping rhythm', '设置': 'set', '添加': 'add', '二维码': 'qr code', '扫码': 'qr code',
 '语音助手': 'alexa google assistant', '第三方': '3rd-party smart home platforms',
 '夜视': 'night vision', '熟人': 'familiar face recognition', '通知': 'notification', '推送': 'notification',
 '拖地': 'mop', '拖布': 'mop', '水痕': 'streaks', '条纹': 'streaks', '地板': 'floor', '充电座': 'base station',
 '基站': 'base station', '基座': 'base station', '潮湿': 'smell odour damp', '发霉': 'smell odour damp',
 '臭味': 'smell odour',
 '异味': 'smell odour', '吸力': 'suction', '吸尘': 'vacuum', '墙': 'wall', '角落': 'corner', '橱柜': 'cabinet',
 '太阳能': 'solar', '内存卡': 'memory card', '存储卡': 'memory card', '全天': '24/7 continuous',
 '24小时': '24/7 continuous', '连续录像': 'continuous recording', '乳头': 'nipple', '弹性': 'elastic',
 '加热': 'heating', '吸奶器': 'pump',
 '防盗': 'security', '区别': 'difference', '差别': 'difference', '集尘袋': 'dust bag', '尘袋': 'dust bag',
 '倒计时': 'countdown', '边刷': 'side brush', '地毯': 'carpet', '卡住': 'trapped stuck', '被困': 'trapped',
 '通信': 'communication', '通讯': 'communication', '脏': 'dirty', '不工作': 'not working', '不能': 'cannot',
 '无法': 'cannot', '不干净': 'poor cleaning', '清洁效果': 'cleaning performance', '耗电': 'battery drains',
 '掉电': 'battery drains', '电量掉': 'battery drains', '按键': 'button', '按住': 'press hold',
 '水箱': 'water tank', '污水': 'dirty water',
 '清水': 'fresh water', '激光': 'laser', '传感器': 'sensor', '蓝牙': 'bluetooth', '无线': 'wifi', '网络': 'wifi',
 '分辨率': 'resolution', '存储': 'storage', '云': 'cloud', '订阅': 'subscription', '安装': 'install',
 '支架': 'bracket', '太阳能板': 'solar panel', '警报': 'alarm', '警告': 'warning', '提醒': 'notification',
 '对比': 'difference', '耗材': 'accessories', '配件': 'accessories', '更换': 'replace', '多久': 'long',
 '保险': 'insurance', '温度': 'temperature', '指示灯': 'indicator light', '灯': 'light', '撞': 'collide bump',
 '裂': 'broke', '坏': 'broke', '离线': 'offline', '过充': 'overcharge', '保护': 'protection',
 '电池异常': 'battery abnormality', '怎么用': 'use', '用量': 'amount',
 # additions
 '删掉': 'deleted', '删除': 'deleted', '丢失': 'deleted', '莫名其妙': 'unexpectedly', '无故': 'unexpectedly',
 '喇叭罩': 'flange', '尺寸': 'size', '大小': 'size', '人脸': 'face recognition', '识别': 'recognition',
 '曲线': 'curve', '吸力曲线': 'flow curve', '生锈': 'rust', '锈': 'rust', '污渍': 'stains', '顽固': 'stubborn',
 '漏掉': 'miss spots', '漏扫': 'miss spots', '异常': 'anomaly', '断电': 'power-off', '断开': 'disconnection',
 '扫地机': 'robot vacuum', '拖地效果': 'mopping results', '手机': 'phone', '柜子': 'cabinet',
 '家具': 'furniture', '轮子': 'wheel', '提示': 'prompt', '没有': 'no', '不亮': 'not light',
 '不充电': 'unable charging', '充不了电': 'unable charging', '开关': 'power', '关机': 'power off',
 '模式': 'mode', '颜色': 'color', '代表': 'mean', '附带': 'come', '4k': '4k', '家庭中心': 'homebase',
 '主机': 'homebase',
 # new additions
 '喇叭口': 'flange', '接触点': 'contact point', '吸不出来': 'little no output', '出奶量': 'milk output',
 '出奶': 'milk output', '奶量': 'milk output', '时多时少': 'unstable', '不稳定': 'unstable',
 '节奏': 'rhythm', '日志': 'log', '上传': 'upload', '吵': 'noise', '嗡嗡': 'noise', '积水': 'excessive water',
 '水太多': 'excessive water', '出水太多': 'excessive water', '只吸尘': 'vacuum mode', '滚筒': 'roller',
 '自清洁': 'self-cleaning', '便携': 'portable', '回不去': 'reconnect', '连不回': 'reconnect',
 '断开了': 'disconnection', '没反应': 'does not power on', '一直录': 'continuous recording',
 '能不能': 'can', '好处': 'benefit', '升级固件': 'update firmware', '新区域': 'new area',
 '新房间': 'new area', '保存': 'save', '电量': 'battery', '满电': 'full charge',
}
_TR_ITEMS = sorted(TRANSLATIONS.items(), key=lambda kv: -len(kv[0]))

SYN = {'dirt': 'dirty', 'smells': 'smell', 'odor': 'odour', 'stuck': 'trapped', 'wifi': 'wifi',
       'quick': 'fast', 'quickly': 'fast', 'drain': 'drains', 'draining': 'drains', 'weaken': 'weak',
       'weakens': 'weak', 'losing': 'lost',
       'streak': 'streaks', 'lasts': 'last', 'recharge': 'charging', 'charge': 'charging',
       'charged': 'charging', 'tangle': 'tangled', 'photo': 'image', 'picture': 'image', 'video': 'recording',
       'footage': 'recording', 'record': 'recording', 'records': 'recording', 'notifications': 'notification',
       'alert': 'notification', 'nonstop': 'continuous', 'continuously': 'continuous', 'cracked': 'broke',
       'broken': 'broke', 'break': 'broke', 'crack': 'broke', 'cracks': 'broke', 'bump': 'collide',
       'bumping': 'collide', 'collides': 'collide', 'hit': 'collide', 'hits': 'collide', 'rug': 'carpet',
       'rugs': 'carpet', 'dead': 'power', 'blurry': 'blurry', 'dark': 'dark', 'weak': 'weak',
       'barely': 'poor', 'hair': 'poor', 'pick': 'poor', 'picks': 'poor', 'picking': 'poor',
       'connection': 'connect', 'connecting': 'connect', 'disconnected': 'offline', 'hsa': 'hsa',
       'sun': 'solar', 'purchase': 'buy', 'tank': 'tank', 'reboot': 'restart', 'restarting': 'restart',
       'turn': 'power', 'turns': 'power', 'wont': 'cannot', 'cant': 'cannot', 'unable': 'cannot',
       'light': 'light', 'lights': 'light', 'led': 'light', 'indicator': 'indicator', 'warm': 'heating',
       'heat': 'heating', 'heater': 'heating', 'insurance': 'insurance', 'expensive': 'price',
       'noisy': 'noise', 'loud': 'noise', 'sound': 'noise', 'sounds': 'noise',
       # additions
       'disappearing': 'deleted', 'disappear': 'deleted', 'disappears': 'deleted', 'vanish': 'deleted',
       'vanishing': 'deleted', 'vanished': 'deleted', 'removed': 'deleted', 'delete': 'deleted',
       'erased': 'deleted', 'missing': 'miss', 'recognizing': 'recognition', 'recognize': 'recognition',
       'recognizes': 'recognition', 'recognise': 'recognition', 'recognising': 'recognition',
       'recognized': 'recognition', 'faces': 'face', 'dock': 'station', 'docking': 'station',
       'grimy': 'dirty', 'filthy': 'dirty', 'automatically': 'unexpectedly', 'randomly': 'unexpectedly',
       'rusty': 'rust', 'rusted': 'rust', 'rusting': 'rust', 'stubborn': 'stubborn', 'smart': 'smart',
       'assistant': 'assistant', 'sensors': 'sensor', 'fault': 'anomaly', 'faulty': 'anomaly',
       'abnormal': 'anomaly', 'malfunction': 'anomaly', 'charger': 'charging', 'plugged': 'power',
       'shutdown': 'power-off', 'shuts': 'power-off', 'cuts': 'power-off', 'dropping': 'disconnection',
       'drops': 'disconnection', 'disconnects': 'disconnection', 'disconnect': 'disconnection',
       'disconnection': 'disconnection', 'whole': 'continuous', 'skips': 'miss', 'skipping': 'miss',
       'skipped': 'miss', 'missed': 'miss', 'misses': 'miss', 'size': 'size', 'sizes': 'size',
       'hub': 'homebase', 'homebase': 'homebase',
       # new
       'little': 'little', 'fluctuating': 'unstable', 'inconsistent': 'unstable', 'uneven': 'unstable',
       'logs': 'log', 'puddles': 'excessive', 'puddle': 'excessive', 'flooded': 'excessive',
       'wet': 'excessive', 'hum': 'noise', 'humming': 'noise', 'buzzing': 'noise', 'buzz': 'noise',
       'reconnect': 'reconnect', 'pair': 'connect', 'pairing': 'connect', 'dropped': 'disconnection'}

DOMAINS = {
    'camera': re.compile(r'camera|solocam|eufycam|摄像|监控|homebase|夜视|footage|doorbell'),
    'vacuum': re.compile(r'vacuum|\bmop|robovac|扫地|拖地|拖布|边刷|side brush|集尘|dust bag|地毯|carpet|'
                         r'基站|充电座|base station|\bomni\b|\bsweep|cleaning tray|吸尘'),
    'pump': re.compile(r'breast|(?<!water )\bpump\b|吸奶|乳|milk|flange|nipple|喇叭罩|哺乳|lactat|\bmom\b'),
}


def stem(w):
    w = SYN.get(w, w)
    if len(w) > 4 and w.endswith('ing'):
        w = w[:-3]
    elif len(w) > 3 and w.endswith('ed'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    return SYN.get(w, w)


def tokens(text, drop_models=True):
    low = text.lower()
    for zh, en in _TR_ITEMS:
        if zh in low:
            low = low.replace(zh, ' ' + en + ' ')
    out = []
    for w in re.findall(r'[a-z0-9]+', low):
        if w in STOP:
            continue
        if drop_models and re.fullmatch(r'[te]\d[a-z0-9-]+', w):
            continue
        s = stem(w)
        if s and s not in STOP and len(s) > 1:
            out.append(s)
    return out


def terms(text, drop_models=True):
    return set(tokens(text, drop_models))


def bigrams(toks):
    return {(toks[i], toks[i + 1]) for i in range(len(toks) - 1)}


def query_domains(text):
    low = text.lower()
    return {d for d, rx in DOMAINS.items() if rx.search(low)}


_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]
    docs = []
    df = {}
    counts = {d: 0 for d in DOMAINS}
    for sid, row in sources.items():
        if pn not in str(row['PN']).split(';'):
            continue
        title = row['Title']
        tt = tokens(title)
        t = set(tt)
        c = terms(str(row['Content'])[:1500]) - t
        docs.append((sid, title, t, c, bigrams(tt)))
        for w in t | c:
            df[w] = df.get(w, 0) + 1
        blob = (str(title) + ' ' + str(row['Content'])[:300]).lower()
        for d, rx in DOMAINS.items():
            counts[d] += len(rx.findall(blob))
    n = max(len(docs), 1)
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    pdom = None
    if docs:
        best = max(counts, key=lambda k: counts[k])
        if counts[best] > 0:
            pdom = best
    if len(_cache) > 20:
        _cache.clear()
    _cache[key] = (docs, idf, pdom)
    return docs, idf, pdom


def _score(q, total, t, c, idf, qb=None, tb=None):
    st = sum(idf[w] for w in q & t)
    sc = sum(idf[w] for w in q & c)
    s = (st + 0.5 * sc) / (total + 0.08 * sum(idf[w] for w in t - q))
    if qb and tb:
        s += 0.15 * len(qb & tb) / len(qb)
    return st, sc, s


def retrieve(pn, text, sources, limit=3):
    docs, idf, pdom = _index(pn, sources)
    if not docs:
        return []
    qd = query_domains(text)
    if qd and pdom and pdom not in qd:
        return []
    qt = tokens(text)
    q = set(qt)
    qb = bigrams(qt)
    default = math.log(1 + len(docs))
    # unknown terms (not in this product's vocabulary) count only partially
    total = sum(idf[w] if w in idf else 0.3 * default for w in q) if q else 0

    raw = re.findall(r'(?<![A-Za-z0-9])(\d{4}|E[A-Z]\d[A-Z0-9]|E\d{2}[A-Z0-9]?)(?![A-Za-z0-9])', text, re.I)
    codes = [c.upper() for c in raw if c.upper() not in MODEL_CODES]
    if codes:
        hits = []
        for sid, title, t, c, tb in docs:
            if any(re.search(r'(?<![A-Z0-9])' + re.escape(cd) + r'(?![A-Z0-9])', title, re.I) for cd in codes):
                s = _score(q, total, t, c, idf, qb, tb)[2] if total else 0
                hits.append((s, sid))
        if hits:
            hits.sort(key=lambda x: -x[0])
            return [sid for _, sid in hits[:limit]]
    if not q:
        return []
    q = {w for w in q if w in idf} or q
    scored = []
    for sid, title, t, c, tb in docs:
        st, sc, s = _score(q, total, t, c, idf, qb, tb)
        if st <= 0 and sc <= 0:
            continue
        cov = (st + 0.5 * sc) / total
        if st <= 0 and cov < 0.4:
            continue
        if cov < 0.22 or s < 0.2:
            continue
        scored.append((s, sid))
    if not scored:
        return []
    scored.sort(key=lambda x: -x[0])
    best = scored[0][0]
    return [sid for s, sid in scored[:limit] if s >= best * 0.75]
