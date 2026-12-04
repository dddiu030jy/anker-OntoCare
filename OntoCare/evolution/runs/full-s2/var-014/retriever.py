"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('what should i do if my the a an is are it to for of on with and or this that eufy pro omni robot vacuum breast pump anker please how does can s1 t2080 t8d04 why when be have has had was were am in at as by from but not no so me we you your there then than just get got keep keeps still even any one its into out up about too also would could will after before while which who whom do did done'.split())
LIGHT = STOP - {'robot', 'vacuum', 'breast', 'pump'}

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise', '很吵': 'noise', '吵': 'noise',
 '嗡嗡': 'noise', '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset', '序列号': 'serial number',
 '不出水': 'water', '出水': 'water', '烘干': 'dry', '续航': 'battery last', '电池': 'battery', '充电': 'charging',
 '无法开机': 'power', '开机': 'power', '连接': 'connect', '连不上': 'connect', '摄像头': 'camera', '模糊': 'blurry',
 '录像': 'recording', '回充': 'return station', '错误码': 'error', '清洗': 'clean', '消毒': 'sterilize',
 '自定义': 'custom', '吸乳节奏': 'rhythm', '节奏': 'rhythm', '设置': 'set', '保险': 'insurance', '报销': 'insurance',
 '地毯': 'carpet', '拖布': 'mop', '拖地': 'mop', '拖把': 'mop', '吸尘': 'vacuum', '水箱': 'water tank',
 '缺水': 'insufficient water', '清水': 'clean water', '脏水': 'dirty water', '脏': 'dirty', '喇叭罩': 'flange',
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
 '扫地机': 'robot vacuum sweeper',
 # additions
 '充电座': 'base station', '座子': 'base station', '基站': 'base station', '基座': 'base station',
 '积水': 'excessive water', '水太多': 'excessive water', '瓷砖': 'floor', '地板': 'floor', '地面': 'floor',
 '日志': 'log', '上传': 'upload', '风机': 'fan', '风扇': 'fan', '按钮': 'button', '按键': 'button',
 '不亮': 'no light', '没反应': 'power', '充不了电': 'cannot charging', '充不进': 'cannot charging',
 '清扫': 'clean', '打扫': 'clean', '变弱': 'weak', '很弱': 'weak', '灰尘': 'dust', '头发': 'hair',
 '吸力曲线': 'flow curve', '曲线': 'curve', '忽略': 'ignore', '熟人': 'familiar face', '推送': 'notification',
 '灯': 'light', '坏了': 'power', '一直': '', '总是': '', '老是': '', '失败': 'fail', '指示灯': 'light',
 '差别': 'difference', '区别': 'difference', '对比': 'difference', '不同': 'difference',
 '多久': 'last', '能用': 'last', '没电': 'battery power',
}
_TR_ITEMS = sorted(TRANSLATIONS.items(), key=lambda kv: -len(kv[0]))

SYN = {
 'noisy': 'noise', 'loud': 'noise', 'louder': 'noise', 'sound': 'noise', 'sounds': 'noise', 'buzzing': 'noise',
 'wifi': 'wifi', 'wi': 'wifi', 'fi': 'wifi', 'internet': 'wifi', 'network': 'wifi',
 'mopping': 'mop', 'mops': 'mop', 'pad': 'mop', 'cracked': 'broke', 'broken': 'broke', 'break': 'broke',
 'insure': 'insurance', 'hsa': 'insurance', 'fsa': 'insurance', 'reimburse': 'insurance',
 'dropped': 'disconnect', 'disconnected': 'disconnect', 'reconnect': 'connect', 'pairing': 'connect', 'pair': 'connect',
 'deleted': 'delete', 'removed': 'delete', 'erased': 'delete', 'dock': 'station', 'base': 'station', 'hub': 'homebase',
 'homebase': 'homebase', 'cam': 'camera', 'video': 'recording', 'records': 'recording', 'record': 'recording',
 'clip': 'recording', 'clips': 'recording', 'alerts': 'notification', 'alert': 'notification', 'notifications': 'notification',
 'sd': 'memory', 'card': 'memory', 'streaks': 'streak', 'stains': 'stain', 'hardly': 'little', 'factory': 'reset',
 'bumps': 'collide', 'bump': 'collide', 'collides': 'collide', 'hits': 'collide', 'ignore': 'ignore',
 'tray': 'tank', 'container': 'tank', 'holder': 'tank', 'last': 'last', 'lasts': 'last', 'long': 'last',
 'carpets': 'carpet', 'rug': 'carpet', 'rugs': 'carpet', 'drying': 'dry', 'dries': 'dry', 'dried': 'dry',
 'charge': 'charging', 'charges': 'charging', 'charged': 'charging', 'milk': 'milk', 'output': 'output',
 'scan': 'qr', 'qr': 'qr', 'unstable': 'unstable', 'size': 'size', 'sizes': 'size',
 # additions
 'grimy': 'dirty', 'dusty': 'dirty', 'filthy': 'dirty', 'messy': 'dirty',
 'nonstop': 'continuous', 'continuously': 'continuous', 'constantly': 'continuous',
 'logs': 'log', 'uploading': 'upload', 'uploaded': 'upload',
 'dead': 'power', 'died': 'power', 'unresponsive': 'power',
 'buttons': 'button', 'lights': 'light', 'led': 'light', 'indicator': 'light',
 'weak': 'weak', 'weaker': 'weak', 'footage': 'recording',
 'puddles': 'excessive', 'puddle': 'excessive', 'flooded': 'excessive', 'soaking': 'excessive',
 'drains': 'drain', 'draining': 'drain', 'drained': 'drain',
 'fails': 'fail', 'failed': 'fail', 'failing': 'fail', 'failure': 'fail',
 'cut': 'power', 'shutting': 'power', 'shuts': 'power',
}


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


def terms(text, light=False):
    stop = LIGHT if light else STOP
    for zh, en in _TR_ITEMS:
        if zh in text:
            text = text.replace(zh, ' ' + en + ' ')
    toks = re.findall(r'[a-z0-9]+', text.lower())
    out = set()
    for t in toks:
        if t in stop:
            continue
        if re.fullmatch(r'[te]\d{4}[a-z0-9]*', t):
            continue
        s = _stem(t)
        if s and s not in stop and len(s) > 1:
            out.add(s)
    return out


_CACHE = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _CACHE:
        return _CACHE[key]
    docs = []
    df = {}
    vocab = set()
    gdf = {}
    for sid, row in sources.items():
        full = terms(row['Title'] + ' ' + row['Content'], light=True)
        for t in full:
            gdf[t] = gdf.get(t, 0) + 1
        if pn not in row['PN'].split(';'):
            continue
        vocab |= full
        tt = terms(row['Title'])
        ct = terms(row['Content'][:600]) - tt
        docs.append((sid, row['Title'], tt, ct))
        for t in tt | ct:
            df[t] = df.get(t, 0) + 1
    n = max(len(docs), 1)
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    gn = max(len(sources), 1)
    if len(_CACHE) > 20:
        _CACHE.clear()
    _CACHE[key] = (docs, idf, vocab, gdf, gn)
    return _CACHE[key]


CODE_RE = re.compile(r'(?<![A-Za-z0-9])(\d{4}|[A-Za-z]{1,2}\d[A-Za-z0-9]{1,2})(?![A-Za-z0-9])')


def retrieve(pn, text, sources, limit=3):
    docs, idf, vocab, gdf, gn = _index(pn, sources)
    if not docs:
        return []
    # error code matching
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
    # foreign-vocabulary rejection: terms common elsewhere but absent from this product
    q2 = terms(text, light=True)
    if q2:
        gw = {t: math.log(1 + gn / max(gdf.get(t, 1), 1)) for t in q2}
        tot2 = sum(gw.values()) or 1.0
        foreign = [t for t in q2 if gdf.get(t, 0) >= 3 and t not in vocab]
        if foreign:
            wf = sum(gw[t] for t in foreign)
            if (len(foreign) >= 3 and wf / tot2 >= .3) or wf / tot2 >= .4:
                return []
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
        score = cover * .75 + tcover * .25
        if len(mt) + len(mc) < 2 and cover < .6:
            continue
        scored.append((score, cover, sid))
    if not scored:
        return []
    scored.sort(reverse=True)
    best = scored[0]
    if best[0] < .2 or best[1] < .25:
        return []
    return [sid for sc, cv, sid in scored if sc >= best[0] * .7][:limit]
