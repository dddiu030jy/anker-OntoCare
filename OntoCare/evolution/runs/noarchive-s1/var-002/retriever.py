"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens doesn t don doesn do did has have had which who
whom solocam camera e25 e28 c20 s340 t2352 t2353 t2280 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many long'''.split())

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
 '通信': 'communication', '水箱': 'water tank', '不工作': 'not working', '续': 'last',
 '多久': 'how long', '使用时间': 'last', '按键': 'button', '同时按': 'button', '无法': 'cannot', '失败': 'fails',
 '声音': 'audio noise', '清扫': 'cleaning', '打扫': 'cleaning', '扫地机': 'vacuum', '清洁': 'cleaning',
 '吸不干净': 'poor cleaning weak suction', '漏扫': 'poor cleaning', '地板': 'floor', '指示灯': 'indicator light',
 '喇叭口': 'flange', '接触点': 'contact point', '夜视': 'night vision', '夜间': 'night', '晚上': 'night',
 '画面': 'image', '保险': 'insurance', '柜子': 'cabinet', '只吸尘': 'vacuum only', '厚地毯': 'carpet',
 '离线': 'offline', '重新连': 'reconnect connect', '连不上': 'connect fail', '上网': 'wifi',
 '分辨': 'recognize', '识别': 'recognize', '一边': 'while', '电量': 'battery level', '异常': 'abnormal',
 '传感器': 'sensor', '保养': 'maintenance', '耗材': 'accessories', '清洁液': 'cleaning solution',
 '购买': 'buy purchase', '价格': 'price', '保修': 'warranty', '退货': 'return refund',
}
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {'charg': 'charg', 'charge': 'charg', 'drain': 'drain', 'fail': 'fail', 'stuck': 'trapped', 'trap': 'trapped',
       'communicat': 'communication', 'qr': 'qr', 'abnormal': 'abnormal', 'dirty': 'dirty', 'streak': 'streaks',
       'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa', 'power': 'power', 'weak': 'weak',
       'warm': 'heat', 'warming': 'heat', 'heat': 'heat', 'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty',
       'filthy': 'dirty', 'reconnect': 'connect', 'disconnect': 'connect', 'anomaly': 'abnormal',
       'abnormality': 'abnormal', 'insur': 'insurance', 'insurance': 'insurance', 'cabinet': 'cabinet',
       'furniture': 'cabinet', 'dark': 'night', 'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet',
       'carpets': 'carpet', 'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last'}


def stem(w):
    if len(w) > 5 and w.endswith('ing'):
        w = w[:-3]
    elif len(w) > 4 and w.endswith('ed'):
        w = w[:-2]
    elif len(w) > 4 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    if len(w) > 3 and w.endswith('e'):
        w = w[:-1]
    return SYN.get(w, w)


def translate(text):
    for zh in _TKEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


def terms(text):
    text = translate(text)
    toks = re.findall(r'[a-z0-9]+', text.lower())
    return {stem(t) for t in toks if t not in STOP and not re.fullmatch(r'[te]\d{4}[a-z0-9]*|s\d{3}', t)}


# device-type guard: (query words, title substrings that must exist for the product)
GROUPS = [
    (('camera', 'cameras', 'solocam', 'doorbell'), ('cam',)),
    (('vacuum', 'vacuums', 'mop', 'mopping', 'sweeper'), ('vacuum', 'mop', 'robot', 'omni', 'clean', 'station')),
    (('pump', 'pumps', 'milk'), ('pump', 'milk')),
]

_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]
    rows = []
    titles = []
    for sid, row in sources.items():
        if pn in row['PN'].split(';'):
            rows.append((sid, terms(row['Title']), terms(row['Content'][:1500])))
            titles.append(row['Title'].lower())
    n = len(rows) or 1
    df = {}
    for _, t, c in rows:
        for w in t | c:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    ttext = ' '.join(titles)
    _cache.clear()
    _cache[key] = (rows, idf, ttext)
    return _cache[key]


def retrieve(pn, text, sources, limit=3):
    rows, idf, ttext = _index(pn, sources)
    if not rows:
        return []
    low = translate(text).lower()
    qtoks = set(re.findall(r'[a-z]+', low))
    for qwords, needs in GROUPS:
        if qtoks & set(qwords) and not any(nd in ttext for nd in needs):
            return []
    codes = re.findall(r'(?:错误码|故障码|error(?: code)?|alert|warning|Fehlercode|Probleemcode|Problem Code)\s*[:：]?\s*(\d{4})(?!\d)', text, re.I)
    if codes:
        return [sid for sid, row in sources.items() if pn in row['PN'].split(';') and any(re.search(r'(?<![A-Z0-9])' + re.escape(code) + r'(?![A-Z0-9])', row['Title'], re.I) for code in codes)][:limit]
    bare = re.findall(r'(?<![A-Za-z0-9])([0-9]{4}|[A-Z]{1,2}[0-9][0-9A-Z])(?![A-Za-z0-9])', text)
    if bare:
        hit = [sid for sid, row in sources.items() if pn in row['PN'].split(';') and any(re.search(r'(?<![A-Z0-9])' + re.escape(b) + r'(?![A-Z0-9])', row['Title']) for b in bare)]
        if hit:
            return hit[:limit]
    query = terms(text)
    q = {w for w in query if w in idf}
    if not q:
        return []
    total = sum(idf[w] for w in q)
    scored = []
    for sid, t, c in rows:
        tm = q & t
        cm = (q & c) - t
        if not tm and len(cm) < 2:
            continue
        s = sum(idf[w] for w in tm) + 0.3 * sum(idf[w] for w in cm)
        cov = s / total
        prec = s / (s + 0.15 * sum(idf[w] for w in t - q) + 1e-9)
        score = cov * (0.6 + 0.4 * prec)
        if len(tm) < 2 and len(q) > 2 and sum(idf[w] for w in tm) < 0.4 * total:
            if not (tm and score >= 0.4):
                continue
        scored.append((score, sid))
    if not scored:
        return []
    scored.sort(reverse=True)
    best = scored[0][0]
    if best < 0.22:
        return []
    return [sid for s, sid in scored[:limit] if s >= max(0.22, 0.65 * best)]
