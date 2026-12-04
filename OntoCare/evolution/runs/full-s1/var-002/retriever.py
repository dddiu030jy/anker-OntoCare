"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this that these those
eufy pro omni robot vacuum breast pump anker please how does can s1 t2080 t8d04 when why will be in at by
from as have has had not no am was were we you your me get got there then than so but about any some
keeps keep still just really seem seems why which who whom whose where also very too out up down into
solocam s340 camera cameras e25 e28 c20 s4 t8170 t2352 t2353 t2280 t2071 problem issue issues work works
working use using used one two need want like help they them its do doing done even only instead
anymore suddenly always never ever much many more most make made over after before while does did'''.split())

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
 '夜视': 'night vision', '熟人': 'familiar face', '通知': 'notification', '推送': 'notification',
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
}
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
       'noisy': 'noise', 'loud': 'noise', 'sound': 'noise', 'sounds': 'noise'}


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


def terms(text, drop_models=True):
    low = text.lower()
    for zh, en in TRANSLATIONS.items():
        if zh in low:
            low = low.replace(zh, ' ' + en + ' ')
    out = set()
    for w in re.findall(r'[a-z0-9]+', low):
        if w in STOP:
            continue
        if drop_models and re.fullmatch(r'[te]\d[a-z0-9-]+', w):
            continue
        s = stem(w)
        if s and s not in STOP and len(s) > 1:
            out.add(s)
    return out


_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]
    docs = []
    df = {}
    for sid, row in sources.items():
        if pn not in str(row['PN']).split(';'):
            continue
        t = terms(row['Title'])
        c = terms(str(row['Content'])[:1500]) - t
        docs.append((sid, row['Title'], t, c))
        for w in t | c:
            df[w] = df.get(w, 0) + 1
    n = max(len(docs), 1)
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    if len(_cache) > 20:
        _cache.clear()
    _cache[key] = (docs, idf)
    return docs, idf


def _score(q, total, t, c, idf):
    st = sum(idf[w] for w in q & t)
    sc = sum(idf[w] for w in q & c)
    s = (st + 0.5 * sc) / (total + 0.15 * sum(idf[w] for w in t - q))
    return st, sc, s


def retrieve(pn, text, sources, limit=3):
    docs, idf = _index(pn, sources)
    if not docs:
        return []
    q = terms(text)
    default = math.log(1 + len(docs))
    total = sum(idf.get(w, default) for w in q) if q else 0

    raw = re.findall(r'(?<![A-Za-z0-9])(\d{4}|E[A-Z]\d[A-Z0-9]|E\d{2}[A-Z0-9]?)(?![A-Za-z0-9])', text, re.I)
    codes = [c.upper() for c in raw if c.upper() not in MODEL_CODES]
    if codes:
        hits = []
        for sid, title, t, c in docs:
            if any(re.search(r'(?<![A-Z0-9])' + re.escape(cd) + r'(?![A-Z0-9])', title, re.I) for cd in codes):
                s = _score(q, total, t, c, idf)[2] if total else 0
                hits.append((s, sid))
        if hits:
            hits.sort(key=lambda x: -x[0])
            return [sid for _, sid in hits[:limit]]
    if not q:
        return []
    scored = []
    for sid, title, t, c in docs:
        st, sc, s = _score(q, total, t, c, idf)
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
