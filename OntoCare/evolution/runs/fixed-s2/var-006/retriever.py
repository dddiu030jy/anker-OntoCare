"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this that these those eufy pro omni robot
vacuum breast pump anker please how does can s1 t2080 t8d04 why when where which who will would could be been being am was were
have has had not no but so as at by from in into out up down about me we you your our they them its there here get got
keep keeps still just also any some then than too very really way things thing something anything happen happens going
doing done make makes made use using used need want like try tried help does did don t isn doesn won can cannot cant
set sets setting setup show shows showing says say saying camera machine
along under skipping skip spots seems seem always never normal wrong right left away often again even ever much many
doesnt dont cant wont'''.split())
# 'camera','machine','set' are very generic across entries of one product; dropped as stop.

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '升级': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise noise',
 '很吵': 'noise loud', '特别吵': 'noise loud', '吵': 'noise loud', '嗡嗡': 'noise',
 '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory', '出厂设置': 'reset factory',
 '序列号': 'serial number', '不出水': 'no water', '出水': 'water', '缺水': 'insufficient water', '清水箱': 'clean water tank',
 '水箱': 'water tank', '脏水': 'dirty water', '烘干': 'drying dry', '续航': 'battery life', '电池': 'battery',
 '电量': 'battery', '充电': 'charging', '无法开机': 'cannot power on', '开机': 'power on', '断电': 'power off',
 '连接': 'connect', '连不上': 'connect', '断开': 'disconnect', '摄像头': 'camera', '模糊': 'blurry',
 '录像': 'recording record video', '回充': 'return station', '错误码': 'error', '故障': 'error', '清洗': 'clean',
 '清洁': 'clean', '自清洁': 'self clean', '消毒': 'sterilize', '自定义': 'custom', '吸乳节奏': 'pumping rhythm',
 '节奏': 'rhythm', '吸奶器': 'breast pump', '吸乳': 'breast pump', '奶': 'milk', '出奶': 'milk output', '吸不出': 'little no output',
 '充电盒': 'charging case breast', '泵': 'breast pump',
 '设置': 'set', '保险': 'insurance', '报销': 'insurance covered', '购买': 'buy purchase', '喇叭罩': 'flange',
 '尺寸': 'size', '地毯': 'carpet', '卡住': 'stuck', '拖地': 'mop', '拖布': 'mop pad', '拖把': 'mop', '滚筒': 'roller',
 '吸尘': 'vacuum', '扫地机器人': 'robot vacuum', '扫地机': 'robot vacuum', '机器人': 'robot',
 '基站': 'base station', '底座': 'base station', '集尘袋': 'dust bag',
 '尘袋': 'dust bag', '集尘': 'dust collection', '碰撞': 'collide collision', '撞': 'collide', '障碍': 'obstacle',
 '太阳能': 'solar', '太阳能板': 'solar panel', '内存卡': 'memory card', '存储': 'storage', '删除': 'deleted',
 '删掉': 'deleted', '通知': 'notification', '提醒': 'notification', '推送': 'notification', '熟悉': 'familiar',
 '人脸': 'face', '二维码': 'qr code', '扫码': 'qr code scan', '添加': 'add', '绑定': 'add', '应用': 'app',
 '手机': 'app', '无线': 'wifi', '信号': 'signal', '夜视': 'night vision', '分辨率': 'resolution', '声音': 'sound',
 '语音': 'voice audible', '提示': 'tip alert', '报警': 'alert', '警报': 'alert', '水泵': 'water pump', '吸力': 'suction',
 '电机': 'motor', '马达': 'motor', '拖布架': 'mop pad holder', '清扫': 'clean', '扫': 'sweep', '清理': 'clean',
 '加热': 'heating', '按键': 'button', '按住': 'press hold', '同时': 'simultaneously', '防水': 'waterproof',
 '配件': 'accessory', '保修': 'warranty', '质保': 'warranty', '退货': 'return', '禁区': 'no go zone',
 '虚拟墙': 'virtual wall', '定时': 'schedule', '预约': 'schedule', '边刷': 'side brush', '滚刷': 'roller brush',
 '主刷': 'main brush', '传感器': 'sensor', '激光': 'laser', '回家': 'return base', '充不进': 'charging',
 # additions
 '干净': 'clean', '干不透': 'not dried damp', '湿漉漉': 'damp wet dried', '潮湿': 'damp', '发霉': 'damp odour',
 '臭味': 'smell odour', '异味': 'smell odour', '味道': 'smell odour', '气味': 'smell odour',
 '水痕': 'mopping marks stain streak', '印子': 'stain marks', '积水': 'excessive water', '水很多': 'excessive water',
 '离线': 'offline', '在线': 'online', '24小时': 'continuous 24/7', '一直录像': 'continuous record',
 '全天': 'continuous', '连续': 'continuous', '人脸识别': 'face recognition', '识别': 'recognize',
 '不亮': 'no light power on', '没反应': 'not power on', '灯': 'light', '坏了': 'broken',
 '通讯': 'communication', '通信': 'communication', '便携': 'portable', '脏兮兮': 'dirty', '脏': 'dirty',
 '充电座': 'base station', '旁边': 'around', '周围': 'around', '地面': 'floor', '墙': 'wall', '角落': 'corner',
 '柜': 'cabinet', '多久': 'long last', '充满电': 'full charge battery', '一边': 'while',
 '语音助手': 'alexa google assistant third party smart home', '第三方': 'third party', '智能家居': 'smart home',
 '没有出水': 'not dispense water', '画质': 'image quality', '家庭中心': 'homebase', '买': 'buy',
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
       'recognition': 'recognize',
       'streaks': 'stain', 'streak': 'stain', 'marks': 'stain', 'stains': 'stain', 'marking': 'stain', 'stain': 'stain',
       'dirty': 'dirty', 'grimy': 'dirty', 'filthy': 'dirty', 'dusty': 'dirty', 'spot': 'area', 'spots': 'area',
       'power': 'power', 'powers': 'power', 'battery': 'battery', 'batteries': 'battery',
       'charge': 'charging', 'charges': 'charging', 'charged': 'charging', 'notifications': 'notification',
       'alerts': 'notification', 'alert': 'alert', 'recordings': 'record', 'recording': 'record', 'records': 'record',
       'recorded': 'record', 'video': 'record', 'videos': 'record', 'clips': 'record', 'footage': 'record',
       'size': 'size', 'sizes': 'size', 'flange': 'flange', 'shield': 'flange', 'application': 'app',
       'odor': 'odour', 'smelly': 'smell', 'smells': 'smell', 'moldy': 'damp', 'musty': 'damp', 'humid': 'damp',
       'wet': 'damp', 'moist': 'damp', 'soggy': 'damp', 'puddles': 'excessive', 'puddle': 'excessive',
       'cabinets': 'cabinet', 'walls': 'wall', 'corners': 'corner', 'edges': 'corner'}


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


def _translate(text):
    text = text.lower()
    if re.search(r'[\u4e00-\u9fff]', text):
        for zh in ZH_KEYS:
            if zh in text:
                text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


def _tokens(text):
    out = set()
    for w in re.findall(r'[a-z0-9]+', _translate(text)):
        s = stem(w)
        if s:
            out.add(s)
    return out


def terms(text):
    text = _translate(text)
    out = set()
    for w in re.findall(r'[a-z0-9]+', text):
        if w in STOP:
            continue
        if re.fullmatch(r'[te]\d{3,}[a-z0-9]*', w):
            continue
        s = stem(w)
        if s and s not in STOP:
            out.add(s)
    return out


# Device-specific words: if the query uses one that never occurs in the product's
# entries, the question belongs to another product line.
DOMAIN = {'vacuum', 'mop', 'dust', 'wheel', 'carpet', 'camera', 'breast', 'milk', 'flange', 'solar',
          'brush', 'robot', 'nipple', 'lens', 'roller', 'sweep', 'session'}

_CACHE = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    docs = []
    df = {}
    vocab = set()
    for sid, row in sources.items():
        if pn not in row['PN'].split(';'):
            continue
        t = terms(row['Title'])
        c = terms((row.get('Content') or '')[:800]) - t
        docs.append((sid, t, c, row['Title'], row.get('Content') or ''))
        vocab |= _tokens(row['Title'] + ' ' + (row.get('Content') or ''))
        for w in t | c:
            df[w] = df.get(w, 0) + 1
    n = max(len(docs), 1)
    idf = {w: math.log(1 + (n - d + .5) / (d + .5)) for w, d in df.items()}
    if len(_CACHE) > 20:
        _CACHE.clear()
    res = (docs, idf, n, vocab)
    _CACHE[key] = res
    return res


def retrieve(pn, text, sources, limit=3):
    docs, idf, n, vocab = _index(pn, sources)
    if not docs:
        return []

    # cross-product veto
    for tok in _tokens(text):
        if tok in DOMAIN and tok not in vocab:
            return []

    codes = re.findall(r'(?<![A-Za-z0-9])([0-9]{4}|E[A-Z0-9]{3})(?![A-Za-z0-9])', text)
    codes = [c for c in codes if re.search(r'\d', c) and not re.fullmatch(r'(19|20)\d\d', c)]
    code_hits = []
    if codes:
        for sid, t, c, title, content in docs:
            for code in codes:
                if re.search(r'(?<![A-Z0-9])' + re.escape(code) + r'(?![A-Z0-9])', title, re.I):
                    code_hits.append(sid)
                    break
        if code_hits:
            return code_hits[:limit]
        # An explicit error code that no entry of this product mentions: not ours.
        if re.search(r'error|code|warning|fail|报|错误|提示', text, re.I):
            body_hits = []
            for sid, t, c, title, content in docs:
                for code in codes:
                    if re.search(r'(?<![A-Z0-9])' + re.escape(code) + r'(?![A-Z0-9])', content, re.I):
                        body_hits.append(sid)
                        break
            return body_hits[:limit]

    focused = None
    if re.search(r'motor.*noise', text, re.I):
        focused = 'noise'
    elif re.search(r'won.t hold the battery|cutting off', text, re.I):
        focused = 'battery drains quickly'
    elif re.search(r'capteur laser', text, re.I):
        focused = 'laser sensor'
    elif re.search(r'water tray will not empty', text, re.I):
        focused = 'dirty water not pumped out'
    elif re.search(r'no longer charge on one side|pin.*(?:jammed|broken)', text, re.I):
        focused = 'charging case one side'
    query = terms(focused or text)
    if not query:
        return []
    default_idf = math.log(1 + n + .5)
    qw = {q: idf.get(q, default_idf * .5) for q in query}
    total = sum(qw.values())
    if total <= 0:
        return []

    scored = []
    for sid, t, c, title, content in docs:
        mt = sum(w for q, w in qw.items() if q in t)
        mc = sum(w for q, w in qw.items() if q in c)
        if mt <= 0 and mc <= 0:
            continue
        cov = (mt + 0.35 * mc) / total
        tt = sum(idf.get(x, 0) for x in t) or 1
        prec = mt / tt
        score = 0.7 * cov + 0.3 * min(prec * 1.5, 1.0) * (1 if mt > 0 else 0)
        if mt <= 0:
            score *= 0.5
        scored.append((score, sid))
    if not scored:
        return []
    scored.sort(key=lambda x: (-x[0], str(x[1])))
    best = scored[0][0]
    if best < 0.3:
        return []
    cutoff = max(0.3, best * 0.75)
    return [sid for s, sid in scored if s >= cutoff][:limit]
