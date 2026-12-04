"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this that these those
eufy pro omni robot vacuum breast pump anker please how does can s1 t2080 t8d04 when why will be in at by
from as have has had not no am was were we you your me get got there then than so but about any some
keeps keep still just really seem seems why which who whom whose where also very too out up down into
solocam s340 camera cameras e25 e28 c20 s4 t8170 t2352 t2353 t2280 t2071 problem issue issues work works
working use using used one two need want like help they them its do doing done'''.split())

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '升级': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise',
 '怪声': 'noise abnormal', '声音': 'noise', '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory',
 '序列号': 'serial number', '不出水': 'no water', '烘干': 'drying', '续航': 'battery last',
 '电池': 'battery', '电量': 'battery', '能用多久': 'last long', '用多久': 'last long', '充电': 'charging',
 '无法开机': 'cannot power on', '开机': 'power on', '连接': 'connect', '连不上': 'connect',
 '连不回去': 'reconnect', '断开': 'reconnect disconnect',
 '摄像头': 'camera', '模糊': 'blurry', '录像': 'recording', '录制': 'recording', '回充': 'return station',
 '错误码': 'error', '清洗': 'clean', '清洁': 'clean', '消毒': 'sterilize', '自定义': 'custom',
 '吸乳节奏': 'pumping rhythm custom rhythm', '节奏': 'rhythm', '设置': 'set', '添加': 'add', '二维码': 'qr code', '扫码': 'qr code',
 '语音助手': 'alexa google assistant', '第三方': '3rd-party smart home platforms',
 '夜视': 'night vision', '熟人': 'familiar face', '人脸识别': 'face recognition', '人脸': 'face',
 '通知': 'notification', '推送': 'notification',
 '拖地': 'mop', '拖布': 'mop', '水痕': 'streaks', '条纹': 'streaks', '地板': 'floor', '充电座': 'base station',
 '基站': 'base station', '潮湿': 'smell odour damp', '发霉': 'smell odour damp', '臭味': 'smell odour',
 '异味': 'smell odour', '吸力': 'suction', '吸尘': 'vacuum', '墙': 'wall', '角落': 'corner', '橱柜': 'cabinet',
 '太阳能': 'solar', '内存卡': 'memory card', '存储卡': 'memory card', '全天': '24/7 continuous',
 '24小时': '24/7 continuous', '一直录': 'continuous recording',
 '连续录像': 'continuous recording', '乳头': 'nipple', '弹性': 'elastic', '加热': 'heating', '吸奶器': 'pump',
 '喇叭口': 'flange', '接触点': 'contact point', '日志': 'log', '上传': 'upload', '保险': 'insurance',
 '过充': 'overcharge', '高清': 'resolution', '画质': 'image quality resolution', '家庭中心': 'homebase',
 '语音': 'voice', '按电源键': 'power button', '没反应': 'no response', '突然': 'suddenly',
 '防盗': 'security', '区别': 'difference', '差别': 'difference', '集尘袋': 'dust bag', '尘袋': 'dust bag',
 '倒计时': 'countdown', '边刷': 'side brush', '滚刷': 'roller brush', '地毯': 'carpet', '卡住': 'trapped stuck', '被困': 'trapped',
 '通信': 'communication', '通讯': 'communication', '脏': 'dirty', '不工作': 'not working', '不能': 'cannot',
 '无法': 'cannot', '不干净': 'poor cleaning', '清洁效果': 'cleaning performance', '耗电': 'battery drains',
 '掉电': 'battery drains', '掉得': 'drains', '按键': 'button', '按住': 'press hold', '水箱': 'water tank', '污水': 'dirty water',
 '清水': 'fresh water', '激光': 'laser', '传感器': 'sensor', '蓝牙': 'bluetooth', '无线': 'wifi', '网络': 'wifi',
 '分辨率': 'resolution', '存储': 'storage', '云': 'cloud', '订阅': 'subscription', '安装': 'install',
 '支架': 'bracket', '太阳能板': 'solar panel', '警报': 'alarm', '警告': 'warning', '提醒': 'notification',
 '对比': 'difference', '耗材': 'accessories', '配件': 'accessories', '更换': 'replace', '多久': 'long',
 '污渍': 'stains', '顽固': 'stubborn', '效果': 'results',
 '吵': 'noise', '嗡嗡': 'noise', '积水': 'excessive water', '漏掉': 'misses', '柜子': 'cabinet',
 '家具': 'furniture', '删掉': 'deleted unexpectedly', '删除': 'deleted', '吸力曲线': 'flow curve',
 '生锈': 'rust rusted', '锈': 'rust rusted', '把手': 'handle', '滚筒': 'roller', '没有出水': 'no water dispense',
 '离线': 'offline', '掉线': 'offline', '亮灯': 'light', '不亮': 'no light', '清洁液': 'cleaning solution',
 # additions
 '分享': 'share', '家里人': 'family member', '家人': 'family member', '共享': 'share',
 '断电': 'power off', '关机': 'power off', '缺水': 'insufficient water alert', '加满': 'full',
 '温度': 'temperature', '指示灯': 'indicator light', '座子': 'base station', '周围': 'around',
 '附近': 'around', '湿漉漉': 'not dried damp', '干不透': 'not dried', '不干': 'not dried',
 '识别': 'recognition', '出奶': 'milk output', '奶量': 'milk output', '奶': 'milk',
 '流量': 'flow', '不稳定': 'unstable', '忽大忽小': 'unstable', '充不了电': 'unable charging',
 '充不进': 'unable charging', '裂': 'broke', '坏了': 'broken', '摔坏': 'broke', '断了': 'broke',
 '帕': 'pa suction', '怎么办': '', '对焦': 'focus', '误报': 'false triggers', '触发': 'triggers',
 '灵敏度': 'sensitivity', '感应': 'motion', '移动侦测': 'motion detection', '保养': 'maintenance',
 '寿命': 'last long', '防水': 'waterproof', '定时': 'schedule', '预约': 'schedule',
 '禁区': 'no-go zone', '虚拟墙': 'virtual wall', '回不去': 'return failed', '回不到': 'return failed',
}
SYN = {'dirt': 'dirty', 'smells': 'smell', 'odor': 'odour', 'stuck': 'trapped', 'wifi': 'wifi',
       'quick': 'fast', 'drain': 'drains', 'weaken': 'weak', 'weakens': 'weak', 'losing': 'lost',
       'streak': 'streaks', 'lasts': 'last', 'recharge': 'charging', 'charge': 'charging',
       'charged': 'charging', 'tangle': 'tangled', 'photo': 'image', 'picture': 'image', 'video': 'recording',
       'record': 'recording', 'records': 'recording', 'notifications': 'notification', 'alert': 'notification',
       'hub': 'homebase', 'dock': 'base', 'anomaly': 'abnormal', 'abnormality': 'abnormal',
       'anomalies': 'abnormal', 'dispense': 'water', 'dry': 'no water', 'noisy': 'noise', 'sound': 'noise',
       'sounds': 'noise', 'disconnected': 'reconnect', 'pairing': 'connect', 'pair': 'connect',
       'recognizing': 'recognition', 'recognize': 'recognition', 'recognized': 'recognition',
       'recognizes': 'recognition', 'louder': 'noise', 'loud': 'noise', 'removed': 'deleted',
       'disappearing': 'deleted', 'disappear': 'deleted', 'disappeared': 'deleted',
       'skipping': 'misses', 'skips': 'misses', 'skip': 'misses', 'missing': 'misses', 'missed': 'misses',
       'unplugged': 'charging', 'dead': 'power',
       # additions
       'warming': 'heating', 'warm': 'heating', 'warmer': 'heating', 'warmth': 'heating',
       'rug': 'carpet', 'rugs': 'carpet', 'died': 'stopped', 'dies': 'stopped', 'die': 'stopped',
       'grimy': 'dirty', 'filthy': 'dirty', 'grime': 'dirty', 'cracked': 'broke', 'broken': 'broke',
       'breaks': 'broke', 'break': 'broke', 'broken': 'broke', 'crack': 'broke', 'snapped': 'broke',
       'continuously': 'continuous', 'nonstop': 'continuous', 'constantly': 'continuous',
       'family': 'family', 'sharing': 'share', 'shared': 'share', 'invite': 'share',
       'unstable': 'unstable', 'inconsistent': 'unstable', 'fluctuating': 'unstable',
       'wet': 'damp', 'soggy': 'damp', 'moist': 'damp', 'damp': 'damp',
       'upgrade': 'update', 'upgrades': 'update', 'upgrading': 'update',
       'offline': 'offline', 'unresponsive': 'response', 'responding': 'response',
       'respond': 'response', 'responds': 'response', 'milk': 'milk', 'tank': 'tank',
       'duration': 'last', 'runtime': 'last', 'lifespan': 'last',
       'difference': 'difference', 'differences': 'difference', 'compare': 'difference',
       'comparison': 'difference', 'versus': 'difference', 'vs': 'difference',
       'indicator': 'indicator', 'led': 'light', 'lights': 'light', 'lit': 'light',
       'powered': 'power', 'power-off': 'power off', 'shutdown': 'power off',
       'shuts': 'power off', 'turns': 'turn'}


def stem(w):
    if w in SYN:
        w = SYN[w]
    if len(w) > 4 and w.endswith('ing'):
        w = w[:-3]
    elif len(w) > 3 and w.endswith('ed'):
        w = w[:-2]
    elif len(w) > 4 and re.search(r'(ses|xes|ches|shes|zes)$', w):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    return w


_ZH_KEYS = sorted(TRANSLATIONS, key=len, reverse=True)


def terms(text, drop_models=True):
    low = text.lower()
    for zh in _ZH_KEYS:
        if zh in low:
            low = low.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    out = set()
    for w in re.findall(r'[a-z0-9]+', low):
        if w in STOP:
            continue
        if drop_models and re.fullmatch(r'[te]\d[a-z0-9-]+', w):
            continue
        s = stem(w)
        for part in s.split():
            part = stem(part) if part != s else part
            if part and part not in STOP and len(part) > 1:
                out.add(part)
    return out


DOMAINS = {
    'pump': ['breast', 'milk', 'nipple', 'flange', '吸奶', '吸乳', '哺乳', '乳头'],
    'cam': ['camera', 'solocam', '摄像头', '监控', 'doorbell'],
    'vac': ['vacuum', 'mop', '扫地', '拖地', '拖布', 'sweep', 'robovac', '扫拖', '吸尘', 'robot'],
}


def _domains(text):
    low = text.lower()
    return {d for d, ws in DOMAINS.items() if any(w in low for w in ws)}


_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]
    docs = []
    df = {}
    dcount = {d: 0 for d in DOMAINS}
    for sid, row in sources.items():
        if pn not in str(row['PN']).split(';'):
            continue
        t = terms(row['Title'])
        c = terms(str(row['Content'])[:1500]) - t
        docs.append((sid, row['Title'], t, c))
        for d in _domains(row['Title']):
            dcount[d] += 1
        for w in t | c:
            df[w] = df.get(w, 0) + 1
    n = max(len(docs), 1)
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    dom = None
    if docs:
        best = max(dcount, key=lambda d: dcount[d])
        if dcount[best] > 0:
            dom = best
    if len(_cache) > 20:
        _cache.clear()
    _cache[key] = (docs, idf, dom)
    return docs, idf, dom


def retrieve(pn, text, sources, limit=3):
    docs, idf, dom = _index(pn, sources)
    if not docs:
        return []
    codes = [c.upper() for c in re.findall(r'(?<![A-Za-z0-9])(\d{4}|E[A-Z]\d[A-Z0-9])(?![A-Za-z0-9])', text, re.I)]
    if codes:
        hits = [sid for sid, title, _, _ in docs
                if any(re.search(r'(?<![A-Z0-9])' + re.escape(c) + r'(?![A-Z0-9])', title, re.I) for c in codes)]
        if hits:
            return hits[:limit]
        return []
    qd = _domains(text)
    if dom and qd and dom not in qd:
        return []
    q = terms(text)
    if not q:
        return []
    default = math.log(1 + len(docs))
    total = sum(idf.get(w, default) for w in q)
    scored = []
    for sid, title, t, c in docs:
        st = sum(idf[w] for w in q & t)
        sc = sum(idf[w] for w in q & c)
        if st <= 0 and sc / total < 0.3:
            continue
        s = (st + 0.5 * sc) / (total + 0.1 * sum(idf[w] for w in t - q))
        if s < 0.17:
            continue
        # off-topic guard: need coverage of the query by real matches
        if (st + sc) / total < 0.22:
            continue
        scored.append((s, sid))
    if not scored:
        return []
    scored.sort(key=lambda x: -x[0])
    best = scored[0][0]
    return [sid for s, sid in scored[:limit] if s >= best * 0.75]
