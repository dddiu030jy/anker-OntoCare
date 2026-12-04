"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('what should i do if my the a an is are it to for of on with and or this that eufy pro omni robot vacuum breast pump anker please how does can s1 t2080 t8d04 why when be have has had was were am in at as by from but not no so me we you your there then than just get got keep keeps still even any one its into out up about too also would could will after before while which who whom do did done really fast quickly'.split())

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise', '很吵': 'noise', '吵': 'noise',
 '嗡嗡': 'noise', '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset', '序列号': 'serial number',
 '不出水': 'water', '出水': 'water', '烘干': 'dry', '续航': 'battery last', '电池': 'battery', '充电': 'charging',
 '无法开机': 'power', '开机': 'power', '连接': 'connect', '连不上': 'connect', '摄像头': 'camera', '模糊': 'blurry',
 '录像': 'recording', '回充': 'return station', '错误码': 'error', '清洗': 'clean', '消毒': 'sterilize',
 '自定义': 'custom', '吸乳节奏': 'rhythm', '节奏': 'rhythm', '设置': 'set', '保险': 'insurance', '报销': 'insurance',
 '地毯': 'carpet', '拖布': 'mop', '拖地': 'mop', '拖把': 'mop', '吸尘': 'vacuum', '水箱': 'water tank',
 '缺水': 'insufficient water', '清水': 'clean water', '脏水': 'dirty water', '脏': 'dirty', '喇叭罩': 'flange',
 '喇叭口': 'flange', '接触点': 'contact point', '没反应': 'stopped working', '按键': 'button', '灯': 'light',
 '臭味': 'smell odour', '发霉': 'smell', '潮湿': 'damp', '异常': 'exception', '倒计时': 'countdown',
 '漏掉': 'misses', '弹性': 'elastic', '乳头': 'nipple', '条纹': 'streak', '耗电': 'battery', '多耗': 'battery',
 '24小时': '24 continuous', '一直录': 'continuous recording', '加热功能': 'heating function',
 '尺寸': 'size', '太阳能板': 'solar panel', '太阳能': 'solar', '删': 'delete', '删除': 'delete', '断电': 'power off', '断开': 'disconnect',
 '通知': 'notification', '出奶': 'milk output', '吸不出': 'little no milk', '奶': 'milk', '吸奶': 'milk',
 '保存': 'save', '最多': 'maximum', '碰撞': 'collide', '撞': 'collide', '障碍': 'obstacle', '卡住': 'stuck',
 '集尘': 'dust collection', '尘袋': 'dust bag', '已满': 'full', '边刷': 'side brush', '滚刷': 'roller brush',
 '滚筒': 'roller', '自清洁': 'self-cleaning', '语音': 'voice', '提示': 'alert', '分辨': 'recognize', '识别': 'recognize',
 '加热': 'heating', '温度': 'temperature', '防水': 'waterproof', '存储': 'memory card', '内存卡': 'memory card',
 '家人': 'familiar face', '人脸': 'face', '添加': 'add', '扫码': 'qr code', '二维码': 'qr code', '应用': 'app',
 '无法': 'cannot', '不能': 'cannot', '怎么办': '', '怎么': '', '吸力': 'suction', '划痕': 'scratch', '污渍': 'stain',
 '水痕': 'streak stain mopping marks', '痕迹': 'marks', '激光': 'laser', '传感器': 'sensor', '夜视': 'night vision',
 '分辨率': 'resolution', '网络': 'wifi', '信号': 'signal', '重启': 'restart', '电机': 'motor', '马达': 'motor',
 '墙角': 'corner wall', '边缘': 'edge', '日志': 'log', '上传': 'upload', '基座': 'station', '基站': 'station',
 '充不了电': 'unable charge', '不亮': 'light', '升级': 'update', '失败': 'failed', '基地': 'station',
 '离线': 'offline', '分享': 'share', '家里人': 'family members', '电量': 'battery', '掉得': 'drains',
 '没电': 'drains', '座子': 'station', '没有出水': 'does not dispense water', '不出水': 'does not dispense water',
 '变弱': 'weak', '很差': 'poor', '清扫效果': 'cleaning performance', '一直是干的': 'not dispense water',
 '只吸尘': 'set vacuum only', '4K': '4k', '4k': '4k',
}
_TR_ORDER = sorted(TRANSLATIONS.items(), key=lambda kv: -len(kv[0]))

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
 'grimy': 'dirty', 'corners': 'corner', 'walls': 'wall', 'upgrade': 'update', 'upgrading': 'update',
 'died': 'stopped', 'dead': 'stopped', 'stop': 'stopped', 'stops': 'stopped', 'unresponsive': 'stopped',
 'warming': 'heating', 'warm': 'heating', 'warmer': 'heating', 'heat': 'heating', 'heated': 'heating',
 'nonstop': 'continuous', 'continuously': 'continuous', 'constantly': 'continuous',
 'smell': 'smell', 'smells': 'smell', 'odor': 'smell', 'odour': 'smell', 'stink': 'smell', 'musty': 'smell',
 'moldy': 'smell', 'damp': 'smell', 'error': 'exception', 'errors': 'exception', 'abnormal': 'exception',
 'drain': 'drains', 'draining': 'drains', 'missing': 'misses', 'miss': 'misses', 'missed': 'misses',
 'skips': 'misses', 'skipping': 'misses', 'elastic': 'elastic', 'stretchy': 'elastic',
 'buttons': 'button', 'lights': 'light', 'led': 'light', 'flashing': 'blink', 'blinking': 'blink',
 'countdown': 'countdown', 'timer': 'countdown',
 'anomaly': 'exception', 'anomalies': 'exception', 'abnormality': 'exception',
 'sensors': 'sensor', 'weaker': 'weak', 'weakened': 'weak', 'family': 'family', 'share': 'share', 'sharing': 'share',
 'shared': 'share', 'offline': 'offline', 'adding': 'add', 'added': 'add', 'turn': 'power', 'activated': 'power',
}

# device-type words: if the query has one and no entry for this product mentions it, abstain
FOREIGN = {'camera', 'recording', 'solar', 'homebase', 'nipple', 'flange', 'milk', 'resolution', '4k'}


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


def terms(text):
    for zh, en in _TR_ORDER:
        if zh in text:
            text = text.replace(zh, ' ' + en + ' ')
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
    for sid, row in sources.items():
        if pn not in row['PN'].split(';'):
            continue
        tt = terms(row['Title'])
        ct = terms(row['Content'][:600]) - tt
        docs.append((sid, row['Title'], tt, ct, row['Content'].upper()))
        for t in tt | ct:
            df[t] = df.get(t, 0) + 1
    n = max(len(docs), 1)
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    if len(_CACHE) > 20:
        _CACHE.clear()
    _CACHE[key] = (docs, idf)
    return docs, idf


CODE_RE = re.compile(r'(?<![A-Za-z0-9])(\d{4}|[A-Za-z]{1,2}\d[A-Za-z0-9]{1,2})(?![A-Za-z0-9])')


def retrieve(pn, text, sources, limit=3):
    docs, idf = _index(pn, sources)
    if not docs:
        return []
    codes = set()
    for m in CODE_RE.finditer(text):
        c = m.group(1)
        if re.fullmatch(r'[teTE]\d{4}', c):
            continue
        if re.fullmatch(r'\d{4}', c) or re.search(r'\d', c) and re.search(r'[A-Za-z]', c) and not re.fullmatch(r'[teTE]\d.*', c):
            codes.add(c.upper())
    codes.discard('4K')
    if codes:
        hits = []
        pats = [re.compile(r'(?<![A-Z0-9])' + re.escape(c) + r'(?![A-Z0-9])') for c in codes]
        for sid, title, tt, ct, craw in docs:
            tu = title.upper()
            if any(p.search(tu) for p in pats):
                hits.append(sid)
        if hits:
            return hits[:limit]
        chits = [sid for sid, title, tt, ct, craw in docs if any(p.search(craw) for p in pats)]
        if chits:
            return chits[:1]
        if any(re.fullmatch(r'\d{4}', c) for c in codes):
            return []
    q = terms(text)
    if not q:
        return []
    if any(t in FOREIGN and t not in idf for t in q):
        return []
    qw = {t: idf.get(t, 0.0) for t in q}
    total = sum(qw.values())
    if total <= 0:
        return []
    scored = []
    for sid, title, tt, ct, craw in docs:
        mt = [t for t in q if t in tt]
        mc = [t for t in q if t in ct]
        if not mt and len(mc) < 2:
            continue
        s_title = sum(qw[t] for t in mt)
        s_cont = sum(qw[t] for t in mc) * .35
        cover = (s_title + s_cont) / total
        tcover = s_title / (sum(idf.get(t, 0) for t in tt) or 1)
        score = cover * .75 + tcover * .25
        # penalise title terms the query never mentions (generic near-duplicates)
        extra = sum(idf.get(t, 0) for t in tt if t not in q)
        tall = sum(idf.get(t, 0) for t in tt) or 1
        score -= .04 * extra / tall
        if len(mt) + len(mc) < 2 and cover < .6:
            continue
        scored.append((score, cover, sid, len(mt)))
    if not scored:
        return []
    scored.sort(reverse=True)
    best = scored[0]
    cmin = .22 if best[3] >= 2 else .3
    if best[0] < .2 or best[1] < cmin:
        return []
    return [sid for sc, cv, sid, k in scored if sc >= best[0] * .75][:limit]
