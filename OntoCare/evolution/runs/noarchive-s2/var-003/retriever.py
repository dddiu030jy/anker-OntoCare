"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum
breast pump anker please how does can s1 t2080 t8d04 why when me be been am was were will would could that
there in at as by from but so then than too very just still get got have has had its into out up about any
some one you your we our they them he she his her which who whom whose where while after before again also
even only own same such both each few more most other not now let know keep want need way thing something
anything seems seem like using use used always never really much many lot every'''.split())

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise', '很吵': 'noise loud',
 '吵': 'noise loud', '嗡嗡': 'noise', '漏水': 'water leak', '滤网': 'filter', '重置': 'reset',
 '恢复出厂': 'reset', '出厂设置': 'reset', '序列号': 'serial number', '不出水': 'no water dispense',
 '出水': 'water dispense', '烘干': 'dry drying', '干不透': 'dried damp', '湿漉漉': 'damp', '续航': 'battery life',
 '电池': 'battery', '电量': 'battery', '充电': 'charging', '无法开机': 'power on', '开机': 'power on',
 '断电': 'power off', '关机': 'power off', '连接': 'connect', '连不上': 'connect', '重连': 'reconnect',
 '断开': 'disconnection', '摄像头': 'camera', '摄像机': 'camera', '模糊': 'blurry', '录像': 'recording video',
 '录制': 'recording', '删除': 'deleted', '删掉': 'deleted', '回充': 'return station', '错误码': 'error',
 '清洗': 'clean', '清洁': 'clean', '消毒': 'sterilize', '自定义': 'custom', '吸乳节奏': 'pumping rhythm',
 '节奏': 'rhythm', '设置': 'set', '保险': 'insurance', '报销': 'insurance', '购买': 'buy', '买': 'buy',
 '喇叭罩': 'flange', '喇叭口': 'flange', '护罩': 'flange', '尺寸': 'size', '地毯': 'carpet', '拖布': 'mop',
 '拖地': 'mop', '拖把': 'mop', '吸尘': 'vacuum', '扫地机': 'robot', '缺水': 'insufficient water',
 '清水箱': 'clean water tank', '水箱': 'water tank', '脏水': 'dirty water', '尘袋': 'dust bag',
 '集尘': 'dust collection', '碰撞': 'collide', '撞': 'collide', '通知': 'notification', '推送': 'notification',
 '添加': 'add', '失败': 'fails', '太阳能板': 'solar panel', '太阳能': 'solar', '吸奶器': 'pump',
 '吸奶': 'pump', '出奶': 'milk output', '奶': 'milk', '不稳定': 'unstable', '内存卡': 'memory card',
 '存储卡': 'memory card', '存储': 'storage', '分辨率': 'resolution', '分辨': 'recognize', '识别': 'recognize',
 '卡住': 'stuck', '拖地痕': 'mopping marks', '水渍': 'stain marks', '污渍': 'stain marks', '条纹': 'streaks',
 '滚筒': 'roller', '自清洁': 'self-cleaning', '家人': 'family member', '熟悉面孔': 'familiar face',
 '熟人': 'familiar face', '人脸': 'face', '夜视': 'night vision', '信号': 'signal', '电机': 'motor',
 '马达': 'motor', '吸力': 'suction', '加热': 'heating', '应用': 'app', '二维码': 'qr code', '扫码': 'qr code',
 '定位': 'positioning', '激光': 'laser', '传感器': 'sensor', '边刷': 'side brush', '滚刷': 'roller brush',
 '尘盒': 'dust bin', '报警': 'alert', '警报': 'alert', '提示': 'tip', '基站': 'base station',
 '底座': 'base station', '水泵': 'pump', '堵塞': 'clogged', '拖布架': 'mop pad holder',
 '清洁液': 'cleaning solution', '清洁剂': 'cleaning solution', '保修': 'warranty', '退货': 'return',
 '配件': 'accessories', '托盘': 'tray', '很脏': 'dirty', '脏': 'dirty', '垃圾': 'dirty', '通讯': 'communication',
 '便携': 'portable', '按键': 'button', '按钮': 'button', '指示灯': 'light', '灯': 'light', '模式': 'mode',
 '分享': 'share', '语音助手': 'alexa google assistant smart home', '语音': 'voice', '第三方': 'third-party',
 '智能家居': 'smart home', '乳头': 'nipple', '弹性': 'elastic', '接触点': 'contact point', '裂开': 'broke',
 '裂': 'broke', '坏掉': 'broken', '坏了': 'broken', '损坏': 'broken', '坏': 'broken', '异常': 'abnormal anomaly',
 '重启': 'restart', '通信': 'communication', '水量': 'water flow', '过多': 'excessive', '太多': 'excessive',
 '吸力曲线': 'suction curve', '家庭中心': 'homebase', '画质': 'resolution', '多久': 'how long',
 '用多久': 'last', '怎么用': 'use', '使用': 'use', '正常': 'normal', '摄像': 'camera', '手机': 'phone',
 '离线': 'offline', '掉线': 'offline', '耗电': 'battery drain', '掉电': 'battery drain', '声音': 'audio',
 '充不进': 'not charging', '充不上': 'not charging', '角落': 'corner', '边缘': 'edge', '周围': 'around',
 '电源': 'power', '黑屏': 'black screen', '没反应': 'no response', '缺少': 'missing', '丢失': 'lost',
}
ZH_KEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {'collides': 'collide', 'collision': 'collide', 'bumps': 'collide', 'bump': 'collide', 'hits': 'collide',
       'noisy': 'noise', 'loud': 'noise', 'louder': 'noise', 'wifi': 'wifi', 'disconnect': 'disconnection',
       'disconnected': 'disconnection', 'disconnects': 'disconnection', 'drops': 'disconnection',
       'broke': 'broken', 'cracked': 'broken', 'broken': 'broken', 'erased': 'deleted', 'removed': 'deleted',
       'deleting': 'deleted', 'delete': 'deleted', 'hsa': 'insurance', 'fsa': 'insurance',
       'reimbursed': 'insurance', 'reimbursement': 'insurance', 'covered': 'insurance',
       'coverage': 'insurance', 'sd': 'memory', 'card': 'card', 'pair': 'connect', 'pairing': 'connect',
       'connected': 'connect', 'connecting': 'connect', 'connection': 'connect', 'reconnect': 'reconnect',
       'hub': 'homebase', 'homebase': 'homebase', 'tank': 'tank', 'reservoir': 'tank', 'holder': 'holder',
       'rug': 'carpet', 'rugs': 'carpet', 'carpets': 'carpet', 'dock': 'station', 'base': 'station',
       'stops': 'stop', 'dirty': 'dirty', 'grimy': 'dirty', 'filthy': 'dirty', 'wastewater': 'dirty',
       'dryer': 'dry', 'drying': 'dry', 'dries': 'dry', 'dried': 'dry', 'mopping': 'mop', 'mops': 'mop',
       'vacuuming': 'vacuum', 'recorded': 'recording', 'records': 'recording', 'record': 'recording',
       'recordings': 'recording', 'videos': 'video', 'clips': 'video', 'alerts': 'notification',
       'alert': 'notification', 'notifications': 'notification', 'notify': 'notification',
       'insufficient': 'insufficient', 'low': 'low', 'flow': 'flow', 'size': 'size', 'sizes': 'size',
       'shield': 'flange', 'resetting': 'reset', 'restore': 'reset', 'factory': 'reset', 'streaks': 'streak',
       'marks': 'mark', 'stains': 'stain', 'stained': 'stain', 'lasts': 'last', 'durable': 'last',
       'runtime': 'last', 'scan': 'scan', 'scanning': 'scan', 'adding': 'add', 'added': 'add', 'milk': 'milk',
       'offline': 'offline', 'security': 'camera', 'cam': 'camera', 'solocam': 'camera', 'phone': 'phone',
       'buttons': 'button', 'lights': 'light', 'led': 'light', 'flashes': 'light', 'flashing': 'light',
       'turn': 'power', 'switch': 'mode', 'modes': 'mode', 'charge': 'charging', 'charged': 'charging',
       'charger': 'charging', 'plugged': 'charging', 'dead': 'power', 'wet': 'damp', 'soggy': 'damp',
       'damp': 'damp', 'wetness': 'damp', 'share': 'share', 'sharing': 'share', 'shared': 'share',
       'family': 'family', 'alexa': 'alexa', 'google': 'google', 'assistant': 'assistant',
       'smart': 'smart', 'elastic': 'elastic', 'stretchy': 'elastic', 'nipples': 'nipple',
       'excess': 'excessive', 'excessive': 'excessive', 'puddles': 'excessive', 'leaves': 'leave',
       'communicate': 'communication', 'communicating': 'communication', 'comms': 'communication',
       'battery': 'battery', 'batteries': 'battery', 'rhythms': 'rhythm', 'sessions': 'last',
       'trash': 'dirty', 'debris': 'dirty', 'garbage': 'dirty', 'anomaly': 'anomaly', 'abnormal': 'anomaly',
       'sensors': 'sensor', 'faulty': 'anomaly', 'malfunction': 'anomaly', 'photo': 'video',
       'resolution': 'resolution', '4k': 'resolution', 'hd': 'resolution', 'solar': 'solar',
       'panel': 'panel', 'panels': 'panel', 'sunlight': 'solar'}

_STEM_KEEP = {'bus', 'gas', 'glass', 'mess', 'status', 'pass'}


def stem(w):
    if w in SYN:
        return SYN[w]
    if w in _STEM_KEEP:
        return w
    if len(w) > 4 and w.endswith('ing'):
        w = w[:-3]
    elif len(w) > 3 and w.endswith('ed'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    return SYN.get(w, w)


def _tokens(text):
    for zh in ZH_KEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    out = []
    for w in re.findall(r'[a-z0-9]+', text.lower()):
        if w in STOP:
            continue
        if re.fullmatch(r'[te]\d{4}[a-z0-9]*', w):
            continue
        s = stem(w)
        if s and s not in STOP and len(s) > 1:
            out.append(s)
    return out


def terms(text):
    return set(_tokens(text))


_CACHE = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    idx = _CACHE.get(key)
    if idx is not None:
        return idx
    docs = []
    for sid, row in sources.items():
        if pn not in str(row.get('PN', '')).split(';'):
            continue
        title = str(row.get('Title', ''))
        content = str(row.get('Content', ''))[:900]
        tt = _tokens(title)
        t = set(tt)
        c = terms(content) - t
        bg = set(zip(tt, tt[1:]))
        docs.append((sid, title, t, c, bg))
    n = len(docs) or 1
    df = {}
    for _, _, t, c, _ in docs:
        for w in t | c:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    idx = (docs, idf, n)
    if len(_CACHE) > 50:
        _CACHE.clear()
    _CACHE[key] = idx
    return idx


def _codes(text):
    codes = set(re.findall(r'(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9])', text))
    for m in re.findall(r'(?<![A-Za-z0-9])([A-Z]{1,2}\d[A-Z0-9])(?![A-Za-z0-9])', text):
        if not re.fullmatch(r'[TE]\d{4}', m):
            codes.add(m)
    return codes


def retrieve(pn, text, sources, limit=3):
    docs, idf, n = _index(pn, sources)
    if not docs:
        return []
    codes = _codes(text)
    if codes:
        hit = []
        for sid, title, t, c, bg in docs:
            if any(re.search(r'(?<![A-Za-z0-9])' + re.escape(cd) + r'(?![A-Za-z0-9])', title, re.I) for cd in codes):
                hit.append(sid)
        if hit:
            return hit[:limit]
    qtok = _tokens(text)
    query = set(qtok)
    if not query:
        return []
    known = [q for q in query if q in idf]
    if not known:
        return []
    unknown = [q for q in query if q not in idf]
    vals = sorted(idf.values())
    med = vals[len(vals) // 2] if vals else 1.0
    denom = sum(idf[q] for q in known) + 0.6 * med * len(unknown)
    qbg = set(zip(qtok, qtok[1:]))
    scored = []
    for sid, title, t, c, bg in docs:
        s = 0.0
        tm = 0
        for q in known:
            if q in t:
                s += idf[q]
                tm += 1
            elif q in c:
                s += idf[q] * 0.4
        if tm == 0:
            continue
        cov = s / denom
        prec = tm / (len(t) + 2.0)
        bonus = 0.05 * min(2, len(qbg & bg))
        score = cov * 0.8 + prec * 0.2 + bonus
        scored.append((score, cov, sid))
    if not scored:
        return []
    scored.sort(reverse=True)
    top = scored[0]
    if top[1] < 0.3 or top[0] < 0.28:
        return []
    return [sid for sc, cv, sid in scored[:limit] if sc >= top[0] * 0.85 and cv >= 0.27]
