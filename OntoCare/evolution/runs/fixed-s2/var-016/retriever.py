"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this that these those eufy pro omni robot
vacuum breast pump anker please how does can s1 t2080 t8d04 why when where which who will would could be been being am was were
have has had not no but so as at by from in into out up down about me we you your our they them its there here get got
keep keeps still just also any some then than too very really way things thing something anything happen happens going
doing done make makes made use using used need want like try tried help does did don t isn doesn won can cannot cant
set sets setting setup show shows showing says say saying camera machine always never seems seem feel
stay stays come comes coming much many lot get gets deciding between difference real'''.split())

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '升级': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise noise',
 '很吵': 'noise loud', '特别吵': 'noise loud', '吵': 'noise loud', '嗡嗡': 'noise',
 '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory', '出厂设置': 'reset factory',
 '序列号': 'serial number', '不出水': 'no water', '出水': 'water', '缺水': 'insufficient water', '清水箱': 'clean water tank',
 '水箱': 'water tank', '脏水': 'dirty water', '烘干': 'drying dry', '续航': 'battery life last', '电池': 'battery',
 '电量': 'battery', '充电盒': 'charging case', '充电': 'charging', '无法开机': 'cannot power on', '开机': 'power on', '断电': 'power off',
 '连接': 'connect', '连不上': 'connect', '连不回': 'reconnect', '断开': 'disconnect', '摄像头': 'camera', '模糊': 'blurry',
 '录像': 'recording record video', '回充': 'return station', '错误码': 'error', '故障': 'error', '清洗': 'clean',
 '清洁液': 'cleaning solution', '清洁': 'clean', '自清洁': 'self clean', '消毒': 'sterilize', '自定义': 'custom', '吸乳节奏': 'pumping rhythm',
 '节奏': 'rhythm', '吸奶器': 'breast pump', '吸乳': 'breast pump', '奶': 'milk', '出奶': 'milk output', '吸不出': 'little no output',
 '设置': 'set', '保险': 'insurance', '报销': 'insurance covered', '购买': 'buy purchase', '喇叭罩': 'flange',
 '喇叭口': 'flange', '接触点': 'contact point', '乳头': 'nipple', '弹性': 'elastic', '过充': 'overcharge',
 '尺寸': 'size', '地毯': 'carpet', '卡住': 'stuck', '拖地': 'mop', '拖布': 'mop pad', '拖把': 'mop', '滚筒': 'roller',
 '吸尘': 'vacuum', '扫地机': 'robot', '基站': 'base station homebase', '家庭中心': 'homebase', '底座': 'base station', '座子': 'base station', '集尘袋': 'dust bag',
 '尘袋': 'dust bag', '集尘': 'dust collection', '碰撞': 'collide collision', '撞': 'collide', '障碍': 'obstacle',
 '太阳能板': 'solar panel', '太阳能': 'solar', '内存卡': 'memory card', '存储': 'storage', '删除': 'deleted',
 '删掉': 'deleted', '通知': 'notification', '提醒': 'notification', '推送': 'notification', '熟悉': 'familiar',
 '熟人': 'familiar face', '人脸': 'face', '二维码': 'qr code', '扫码': 'qr code scan', '添加': 'add', '绑定': 'add', '应用': 'app',
 '手机': 'app', '无线': 'wifi', '信号': 'signal', '夜视': 'night vision', '分辨率': 'resolution', '声音': 'sound',
 '语音助手': 'alexa google assistant smart home', '第三方': '3rd party smart home', '智能家居': 'smart home',
 '语音': 'voice audible', '提示': 'tip alert', '报警': 'alert', '警报': 'alert', '水泵': 'pump', '吸力': 'suction',
 '电机': 'motor', '马达': 'motor', '拖布架': 'mop pad holder', '清扫': 'clean', '扫': 'sweep', '清理': 'clean',
 '加热': 'heating', '按键': 'button', '按住': 'press hold', '长按': 'press hold', '同时': 'simultaneously', '防水': 'waterproof',
 '配件': 'accessory', '保修': 'warranty', '质保': 'warranty', '退货': 'return', '禁区': 'no go zone',
 '虚拟墙': 'virtual wall', '定时': 'schedule', '预约': 'schedule', '边刷': 'side brush', '滚刷': 'roller brush',
 '主刷': 'main brush', '传感器': 'sensor', '激光': 'laser', '回家': 'return base', '充不进': 'charging',
 '干不透': 'not dry', '湿漉漉': 'damp', '水痕': 'streak', '条纹': 'streak', '墙角': 'wall corner', '边缘': 'edge',
 '柜子': 'cabinet', '分享': 'share', '家人': 'family', '家里人': 'family', '指示灯': 'light indicator', '灯': 'light',
 '不亮': 'no light', '没反应': 'not respond', '无反应': 'not respond', '只吸尘': 'vacuum only mop', '拖完': 'mop',
 '地板': 'floor', '脏': 'dirty', '绕开': 'avoid', '曲线': 'curve', '区别': 'difference', '不同': 'difference',
 '多久': 'how long last', '能用': 'last', '兼容': 'compatible work',
 '离线': 'offline', '不工作': 'stopped working', '停止工作': 'stopped working', '完全': 'completely',
 '污渍': 'stain stubborn', '顽固': 'stubborn', '积水': 'excessive water', '发霉': 'odour smell', '臭味': 'odour smell',
 '异味': 'odour smell', '潮湿': 'damp', '烫': 'heating burn', '灼伤': 'burn', '通讯': 'communication', '通信': 'communication',
 '日志': 'log', '便携': 'portable', '掉得': 'drain', '没电': 'drain',
 '24小时': 'continuous 24/7 record', '一直录': 'continuous record', '持续录': 'continuous record', '连续录': 'continuous record',
 '画质': 'quality resolution', '4k': '4k resolution', '一直是干的': 'not wet dry', '干的': 'dry', '开启': 'turn on', '打开': 'turn on',
 '托盘': 'tray', '裂开': 'broke', '开裂': 'broke', '破裂': 'broke', '异常': 'exception anomaly', '报错': 'error',
 '垃圾': 'debris', '周围': 'around area', '没被扫到': 'missing cleaning', '扫不到': 'missing cleaning',
 '失败': 'fail', '升不上去': 'fail update', '不能用': 'not work', '坏了': 'broke',
 '突然': '', '一边': '',
 '怎么办': '', '怎么回事': '', '为什么': '', '如何': '', '怎么': '', '是否': '', '能不能': '', '可以': '',
}
ZH_KEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {'wi': 'wifi', 'fi': 'wifi', 'wireless': 'wifi', 'disconnection': 'disconnect', 'disconnected': 'disconnect',
       'reconnect': 'connect', 'connection': 'connect', 'connected': 'connect', 'connecting': 'connect',
       'loud': 'noise', 'noisy': 'noise', 'louder': 'noise', 'sound': 'noise', 'sounds': 'noise',
       'insurance': 'insurance', 'hsa': 'insurance', 'fsa': 'insurance', 'covered': 'insurance',
       'coverage': 'insurance', 'reimbursement': 'insurance', 'reimburse': 'insurance',
       'mopping': 'mop', 'vacuuming': 'vacuum', 'deleted': 'delete', 'removed': 'delete', 'disappear': 'delete',
       'home': 'base', 'hub': 'homebase', 'homebase': 'homebase', 'dock': 'base', 'docking': 'base',
       'station': 'base', 'tank': 'tank', 'holder': 'holder', 'cracked': 'broke', 'broken': 'broke', 'broke': 'broke',
       'drop': 'disconnect', 'dropped': 'disconnect', 'offline': 'disconnect', 'scan': 'scan', 'qr': 'qr',
       'memory': 'sd', 'card': 'sd', 'microsd': 'sd', 'sdcard': 'sd', 'bumps': 'collide', 'bump': 'collide',
       'collides': 'collide', 'collision': 'collide', 'hits': 'collide', 'crash': 'collide',
       'weak': 'weak', 'weakens': 'weak', 'recognize': 'recognize', 'detect': 'recognize', 'identify': 'recognize',
       'streaks': 'streak', 'streak': 'streak', 'marks': 'stain', 'stains': 'stain', 'marking': 'stain', 'stain': 'stain',
       'dirty': 'dirty', 'grimy': 'dirty', 'power': 'power', 'powers': 'power', 'battery': 'battery', 'batteries': 'battery',
       'charge': 'charging', 'charges': 'charging', 'charged': 'charging', 'notifications': 'notification',
       'alerts': 'notification', 'alert': 'alert', 'recordings': 'record', 'recording': 'record', 'records': 'record',
       'recorded': 'record', 'video': 'record', 'videos': 'record', 'clips': 'record', 'footage': 'record',
       'size': 'size', 'sizes': 'size', 'flange': 'flange', 'shield': 'flange', 'application': 'app',
       'warming': 'heating', 'warm': 'heating', 'heat': 'heating', 'heated': 'heating',
       'continuous': 'continuous', 'nonstop': 'continuous', '247': 'continuous',
       'dried': 'dry', 'drying': 'dry', 'damp': 'dry', 'soaked': 'dry', 'wet': 'dry', 'moist': 'dry',
       'sharing': 'share', 'shared': 'share', 'alexa': 'alexa', 'assistant': 'assistant',
       'lasts': 'last', 'long': 'last', 'duration': 'last', 'elastic': 'elastic', 'stretchy': 'elastic',
       'unresponsive': 'respond', 'respond': 'respond', 'responds': 'respond', 'response': 'respond',
       'died': 'power', 'dead': 'power', 'corners': 'corner', 'edges': 'edge',
       'turn': 'power', 'dispens': 'water', 'dispense': 'water', 'dispenses': 'water',
       'stopped': 'stop', 'stops': 'stop', 'stopping': 'stop', 'working': 'work', 'works': 'work', 'worked': 'work',
       'smells': 'odour', 'smell': 'odour', 'odor': 'odour', 'odour': 'odour', 'stinks': 'odour',
       'upgrade': 'update', 'upgrading': 'update', 'updating': 'update', 'updates': 'update',
       'failed': 'fail', 'fails': 'fail', 'failing': 'fail', 'failure': 'fail',
       'anomaly': 'exception', 'abnormal': 'exception', 'anomalies': 'exception', 'exception': 'exception',
       'error': 'error', 'errors': 'error',
       'thirdparty': 'smart', '3rd': 'smart', 'party': 'smart'}


def stem(w):
    if w in SYN:
        return SYN[w]
    if len(w) > 4 and w.endswith('ies'):
        w = w[:-3] + 'y'
    elif len(w) > 4 and w.endswith('ing'):
        w = w[:-3]
    elif len(w) > 3 and w.endswith('ed'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    return SYN.get(w, w)


def _expand(text):
    text = text.lower()
    if re.search(r'[\u4e00-\u9fff]', text):
        for zh in ZH_KEYS:
            if zh in text:
                text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


def toks(text):
    text = _expand(text)
    out = []
    for w in re.findall(r'[a-z0-9]+', text):
        if w in STOP:
            continue
        if re.fullmatch(r'[te]\d{3,}[a-z0-9]*', w):
            continue
        s = stem(w)
        if s and s not in STOP:
            out.append(s)
    return out


def terms(text):
    return set(toks(text))


def _bigrams(lst):
    return {(lst[i], lst[i + 1]) for i in range(len(lst) - 1)}


DOMAIN = {'breast', 'nipple', 'milk', 'lactation', 'pumping', 'mom', 'baby', 'flange',
          'vacuum', 'mop', 'mopping', 'sweeping', 'vacuuming',
          'camera', 'solar', 'doorbell', 'homebase',
          'robot', 'brush', 'station', 'roller', 'dust', 'carpet'}

_CACHE = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    docs = []
    df = {}
    rawcount = {}
    for sid, row in sources.items():
        if pn not in row['PN'].split(';'):
            continue
        content = row.get('Content') or ''
        tl = toks(row['Title'])
        t = set(tl)
        c = terms(content[:1000]) - t
        docs.append((sid, t, c, row['Title'], content, _bigrams(tl)))
        rw = set(re.findall(r'[a-z0-9]+', (row['Title'] + ' ' + content).lower()))
        for w in rw:
            rawcount[w] = rawcount.get(w, 0) + 1
        for w in t | c:
            df[w] = df.get(w, 0) + 1
    n = max(len(docs), 1)
    idf = {w: math.log(1 + (n - d + .5) / (d + .5)) for w, d in df.items()}
    if len(_CACHE) > 20:
        _CACHE.clear()
    res = (docs, idf, n, rawcount)
    _CACHE[key] = res
    return res


def retrieve(pn, text, sources, limit=3):
    docs, idf, n, rawcount = _index(pn, sources)
    if not docs:
        return []
    codes = re.findall(r'(?<![A-Za-z0-9])([0-9]{4}|E[A-Z0-9]{3})(?![A-Za-z0-9])', text)
    codes = [c for c in codes if re.search(r'\d', c) and not re.fullmatch(r'(19|20)\d\d', c)]
    if codes:
        code_hits = []
        for sid, t, c, title, content, bg in docs:
            for code in codes:
                if re.search(r'(?<![A-Z0-9])' + re.escape(code) + r'(?![A-Z0-9])', title, re.I):
                    code_hits.append(sid)
                    break
        if code_hits:
            return code_hits[:limit]
        return []

    expanded = _expand(text)
    rawq = set(re.findall(r'[a-z]+', expanded))
    need = 3 if n >= 6 else 1
    for d in DOMAIN:
        if d in rawq and rawcount.get(d, 0) < need:
            return []

    qlist = toks(text)
    query = set(qlist)
    if not query:
        return []
    qbg = _bigrams(qlist)
    default_idf = math.log(1 + n + .5)
    known = {q for q in query if q in idf}
    if not known:
        return []
    qw = {q: (idf[q] if q in idf else default_idf * .25) for q in query}
    total = sum(qw.values())
    if total <= 0:
        return []

    scored = []
    for sid, t, c, title, content, bg in docs:
        mt = sum(w for q, w in qw.items() if q in t)
        mc = sum(w for q, w in qw.items() if q in c)
        if mt <= 0 and mc <= 0:
            continue
        cov = (mt + 0.5 * mc) / total
        tt = sum(idf.get(x, 0) for x in t) or 1
        prec = mt / tt
        score = 0.5 * cov + 0.5 * min(prec * 1.5, 1.0) * (1 if mt > 0 else 0)
        if mt <= 0:
            score *= 0.6
        nmatch = sum(1 for q in known if q in t or q in c)
        if len(known) >= 3 and nmatch < 2:
            score *= 0.5
        if qbg and bg:
            score += 0.08 * min(len(qbg & bg), 3)
        # tiny tie-break toward tighter titles
        score -= 0.0005 * len(t)
        scored.append((score, sid))
    if not scored:
        return []
    scored.sort(key=lambda x: (-x[0], str(x[1])))
    best = scored[0][0]
    if best < 0.25:
        return []
    cutoff = max(0.25, best * 0.93)
    return [sid for s, sid in scored if s >= cutoff][:limit]
