"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this that eufy pro omni robot
vacuum breast pump anker please how does can s1 me we you your have has had be been am was were when why which
there their its in at by from as but not no so than then too very just about into out up any some will would
could get got want need like also still keeps keep one them they he she him her his who whom whose where while
camera_ really something work works working use using used way much many more most only own''' .split())
KEEP = {'camera', 'work', 'working', 'pump'}
for k in KEEP:
    STOP.discard(k)
STOP -= {'pump'}
STOP |= {'pump_'}

ZH = [
    ('固件', ' firmware '), ('更新', ' update '), ('升级', ' update '), ('地图', ' map '), ('噪音', ' noise '),
    ('异响', ' noise '), ('声音', ' noise sound '), ('太吵', ' noise '), ('漏水', ' water leak '),
    ('滤网', ' filter '), ('重置', ' reset '), ('恢复出厂', ' reset '), ('序列号', ' serial number '), ('不出水', ' no water '),
    ('烘干', ' dry '), ('干不透', ' dry '), ('湿漉漉', ' damp dry '), ('续航', ' battery life '),
    ('充电', ' charging '), ('充不进', ' charging '), ('电量', ' battery '), ('电池', ' battery '),
    ('掉得', ' drain '), ('无法开机', ' power on '), ('开机', ' power on '), ('连接', ' connect '),
    ('连不上', ' connect '), ('离线', ' offline '), ('摄像头', ' camera '), ('模糊', ' blurry '),
    ('录像', ' recording '), ('录制', ' recording '), ('删掉', ' deleted '), ('删除', ' deleted '),
    ('回充', ' return station '), ('错误码', ' error '), ('清洗', ' clean '), ('清洁', ' clean '),
    ('消毒', ' sterilize '), ('自定义', ' custom '), ('吸乳节奏', ' pumping rhythm '), ('节奏', ' rhythm '),
    ('设置', ' set '), ('吸奶器', ' pump '), ('吸力', ' suction '), ('扫地机', ' robot vacuum '),
    ('拖布', ' mop '), ('拖地', ' mop '), ('基站', ' base station '), ('家庭中心', ' homebase '),
    ('太阳能', ' solar '), ('画质', ' resolution '), ('日志', ' log '), ('上传', ' upload '),
    ('传感器', ' sensor '), ('水箱', ' water tank '), ('污水', ' dirty water '), ('水泵', ' pump '),
    ('边刷', ' side brush '), ('滚刷', ' roller brush '), ('集尘', ' dust '), ('尘盒', ' dust bin '),
    ('灰尘', ' dust '), ('头发', ' hair '), ('缠绕', ' tangled '), ('卡住', ' stuck '), ('无法', ' cannot '),
    ('不能', ' cannot '), ('充满', ' full charge '), ('异常', ' abnormal error '), ('故障', ' error fault '),
    ('报错', ' error '), ('提示', ' '), ('警报', ' alert '), ('语音', ' voice '), ('夜视', ' night vision '),
    ('移动侦测', ' motion detection '), ('通知', ' notification '), ('存储', ' storage '), ('内存卡', ' sd card '),
    ('云', ' cloud '), ('防水', ' waterproof '), ('加热', ' heating '), ('温热', ' heating '), ('烫', ' heating burn '),
    ('保险', ' insurance '), ('报销', ' insurance '), ('出奶', ' milk output '),
    ('奶', ' milk '), ('配对', ' pair '), ('绑定', ' bind '), ('墙', ' wall '), ('角落', ' corner '),
    ('橱柜', ' cabinet '), ('不工作', ' stopped working '), ('死机', ' stopped working '),
    ('没反应', ' no response '), ('wifi', ' wifi '), ('网络', ' wifi network '), ('定时', ' schedule '),
    ('禁区', ' no-go zone '), ('多楼层', ' multiple floors '), ('楼层', ' floors '), ('区别', ' difference '),
    ('对比', ' difference '), ('保修', ' warranty '), ('耗材', ' accessories '), ('配件', ' accessories '),
    ('清扫', ' cleaning '), ('电机', ' motor '), ('马达', ' motor '), ('拖', ' mop '), ('吸', ' suction '),
    ('积水', ' excessive water '), ('裂开', ' broke '), ('坏了', ' broke '), ('添加', ' add '),
    ('二维码', ' qr code '), ('缺水', ' insufficient water '), ('人脸', ' face recognition '),
]

SYN = {
    'loud': 'noise', 'noisy': 'noise', 'buzzing': 'noise', 'buzz': 'noise', 'sound': 'noise', 'louder': 'noise',
    'warming': 'heating', 'warm': 'heating', 'heat': 'heating', 'warmer': 'heating', 'heated': 'heating',
    'dead': 'stopped', 'died': 'stopped', 'unresponsive': 'stopped', 'nothing': 'stopped',
    'damp': 'dry', 'wet': 'dry', 'dried': 'dry', 'drying': 'dry', 'soaked': 'dry', 'moist': 'dry',
    'gunk': 'dirty', 'grime': 'dirty', 'filthy': 'dirty', 'dirt': 'dirty',
    'weak': 'weak', 'poor': 'weak', 'bad': 'weak', 'worse': 'weak',
    'offline': 'offline', 'disconnects': 'offline', 'disconnected': 'offline',
    'wont': 'not', 'cant': 'cannot', 'unable': 'cannot', 'couldnt': 'cannot',
    'continuous': 'continuous', 'nonstop': 'continuous', '24/7': 'continuous', 'constantly': 'continuous',
    'ai': 'ai', 'alexa': 'alexa', 'google': 'google', 'homekit': 'homekit',
    'rhythm': 'rhythm', 'rhythms': 'rhythm', 'mode': 'rhythm', 'modes': 'rhythm',
    'drains': 'drain', 'drained': 'drain', 'dropping': 'drain', 'dies': 'drain', 'draining': 'drain',
    'recordings': 'recording', 'footage': 'recording', 'videos': 'recording', 'video': 'recording',
    'film': 'recording', 'record': 'recording', 'records': 'recording',
    'erased': 'deleted', 'missing': 'deleted', 'removed': 'deleted', 'delete': 'deleted',
    'upgrade': 'update', 'upgrades': 'update', 'updating': 'update', 'updated': 'update',
    'hub': 'homebase', 'base': 'base', 'dock': 'base', 'docking': 'base',
    'mopping': 'mop', 'mops': 'mop', 'vacuuming': 'clean', 'cleaning': 'clean', 'cleans': 'clean',
    'warning': 'error', 'fault': 'error', 'alert': 'error', 'abnormal': 'error', 'anomaly': 'error',
    'exception': 'error', 'errors': 'error', 'problem': 'error',
    'charge': 'charging', 'charges': 'charging', 'charged': 'charging', 'power': 'power',
    'plugged': 'charging', 'plug': 'charging',
    'pumped': 'pump', 'pumping': 'pump', 'pumps': 'pump',
    'sun': 'solar', 'panel': 'solar',
    'lasting': 'last', 'long': 'last',
    'smart': 'smart', 'thirdparty': 'smart',
    'adding': 'add', 'added': 'add', 'pair': 'add', 'pairing': 'add',
    'rug': 'carpet', 'rugs': 'carpet', 'carpets': 'carpet',
    'excessive': 'excessive', 'flooded': 'excessive', 'puddles': 'excessive', 'puddle': 'excessive',
    'broken': 'broke', 'cracked': 'broke', 'crack': 'broke', 'damaged': 'broke',
    'faces': 'face', 'insured': 'insurance',
    'reboot': 'reset', 'restart': 'reset', 'factory': 'reset',
    'burn': 'burn', 'burns': 'burn', 'burned': 'burn', 'hot': 'burn', 'scald': 'burn',
    'suctioning': 'suction', 'picks': 'suction', 'pickup': 'suction',
}


def _stem(w):
    if w in SYN:
        return SYN[w]
    if len(w) > 5 and w.endswith('ing'):
        w = w[:-3]
    elif len(w) > 4 and w.endswith('ies'):
        w = w[:-3] + 'y'
    elif len(w) > 4 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    elif len(w) > 4 and w.endswith('ed'):
        w = w[:-2]
    return SYN.get(w, w)


MODEL = re.compile(r'^[te]\d{3,}[a-z0-9]*$')


def terms(text):
    text = text.lower()
    for zh, en in ZH:
        if zh in text:
            text = text.replace(zh, en)
    toks = re.findall(r'[a-z0-9]+', text)
    out = set()
    for t in toks:
        if t in STOP or MODEL.match(t) or len(t) < 2:
            continue
        s = _stem(t)
        if s in STOP or len(s) < 2:
            continue
        out.add(s)
    return out


_CACHE = {}


def _index(sources):
    key = (id(sources), len(sources))
    idx = _CACHE.get(key)
    if idx is not None:
        return idx
    _CACHE.clear()
    docs = {}
    df = {}
    for sid, row in sources.items():
        tt = terms(row.get('Title', '') or '')
        ct = terms((row.get('Content', '') or '')[:1500])
        docs[sid] = (tt, ct, set(row['PN'].split(';')), row.get('Title', '') or '')
        for t in tt | ct:
            df[t] = df.get(t, 0) + 1
    n = max(len(docs), 1)
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    idx = (docs, idf, {})
    _CACHE[key] = idx
    return idx


CODE_RE = re.compile(r'(?<![A-Za-z0-9])([0-9]{4}|[A-Za-z]{1,2}[0-9][A-Za-z0-9])(?![A-Za-z0-9])')


def retrieve(pn, text, sources, limit=3):
    docs, idf, poolcache = _index(sources)
    cand = [sid for sid, d in docs.items() if pn in d[2]]
    if not cand:
        return []

    codes = set()
    for m in CODE_RE.findall(text):
        if m.upper() == pn.upper() or MODEL.match(m.lower()):
            continue
        if re.fullmatch(r'\d{4}', m) or re.search(r'\d', m) and re.search(r'[A-Za-z]', m) and m.upper().startswith('E'):
            codes.add(m.upper())
    if codes:
        hits = []
        for sid in cand:
            title = docs[sid][3].upper()
            if any(re.search(r'(?<![A-Z0-9])' + re.escape(c) + r'(?![A-Z0-9])', title) for c in codes):
                hits.append(sid)
        if hits:
            return hits[:limit]

    pool = poolcache.get(pn)
    if pool is None:
        pool = set()
        for sid in cand:
            pool |= docs[sid][0] | docs[sid][1]
        poolcache[pn] = pool

    q = [t for t in terms(text) if t in idf]  # ignore terms unknown everywhere
    if not q:
        return []
    wsum = sum(idf[t] for t in q)
    if wsum <= 0:
        return []
    scored = []
    for sid in cand:
        tt, ct, _, _ = docs[sid]
        s = 0.0
        tm = 0
        for t in q:
            w = idf[t]
            if t in tt:
                s += w
                tm += 1
            elif t in ct:
                s += w * 0.6
        if s <= 0:
            continue
        cov = s / wsum
        prec = s / (s + 0.1 * sum(idf.get(t, 0) for t in tt - set(q)) + 1e-9)
        scored.append((cov * (0.7 + 0.3 * prec), cov, tm, sid))
    if not scored:
        return []
    scored.sort(reverse=True)
    top = scored[0]
    need = 0.3 if top[2] > 0 else 0.45
    if top[1] < need:
        return []
    out = [sid for sc, cov, tm, sid in scored if sc >= top[0] * 0.85 and cov >= need]
    return out[:limit]
