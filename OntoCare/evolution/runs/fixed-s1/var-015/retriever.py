"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this that eufy pro omni robot vacuum
breast pump anker please how does can s1 t2080 t8d04 me we you your in at be been am was were why when which there
will would could not no any get gets got keep keeps still just from as by so but have has had up out about into then
than too very really seem seems something wrong normal need want like also its it's dont don't doesn doesn't cant
camera solocam s340 e25 e28 c20 s4 cannot all one two'''.split())

TRANSLATIONS = {
 '固件': ' firmware ', '更新': ' update ', '升级': ' update ', '地图': ' map ', '噪音': ' noise ', '异响': ' noise ',
 '噪声': ' noise ', '漏水': ' water leak ', '滤网': ' filter ', '重置': ' reset ', '恢复出厂': ' reset factory ',
 '序列号': ' serial number ', '不出水': ' no water ', '烘干': ' drying dry ', '续航': ' battery last ',
 '电池': ' battery ', '充电': ' charging charge ', '无法开机': ' power on ', '开机': ' power on ', '连接': ' connect ',
 '摄像头': ' ', '模糊': ' blurry ', '录像': ' recording record ', '回充': ' return station ', '错误码': ' error ',
 '清洗': ' clean ', '消毒': ' sterilize ', '自定义': ' custom ', '吸乳节奏': ' custom rhythm ', '设置': ' set setup ',
 '添加': ' add adding ', '扫二维码': ' qr code ', '二维码': ' qr code ', '失败': ' fail ', '手机': ' app phone ',
 '语音助手': ' alexa google assistant ', '夜视': ' night vision ', '晚上': ' night ', '熟人': ' familiar face ',
 '通知': ' notification ', '提醒': ' notification ', '推送': ' notification send ', '水痕': ' streaks ', '条纹': ' streaks ',
 '拖地': ' mop mopping ', '拖布': ' mop ', '充电座': ' base station ', '基站': ' base station ', '脏': ' dirty ',
 '发霉': ' smell odour ', '臭味': ' smell odour ', '异味': ' smell odour ', '吸力': ' suction ', '吸尘': ' vacuum ',
 '沿边': ' wall corner ', '墙': ' wall ', '角落': ' corner ', '边刷': ' side brush ', '滚刷': ' roller brush ',
 '加热': ' heating heat ', '指示灯': ' indicator light ', '乳头': ' nipple ', '弹性': ' elastic ', '吸奶器': ' ',
 '内存卡': ' memory card ', '存储卡': ' memory card ', '太阳能': ' solar panel ', '一直': ' continuous ', '全天': ' continuous 24/7 ',
 '耗电': ' drains battery ', '区别': ' difference ', '差别': ' difference ', '集尘': ' dust bag ', '尘袋': ' dust bag ',
 '被困': ' trapped ', '卡住': ' stuck trapped ', '水箱': ' water tank ', '污水': ' dirty water ', '清水': ' fresh water ',
 '通信': ' communication ', '通讯': ' communication ', '按住': ' press hold button ', '按键': ' button ', '同时': ' ',
 '安装': ' install ', '蓝牙': ' bluetooth ', 'wifi': ' wifi ', '网络': ' wifi network ', '无法': ' cannot ', '不能': ' cannot ',
 '怎么办': ' ', '怎么': ' ', '地毯': ' carpet ', '清扫': ' clean ', '打扫': ' clean ', '扫地': ' clean ', '声音': ' sound audio ',
 '防水': ' waterproof ', '保修': ' warranty ', '配件': ' accessories ', '耗材': ' consumables ', '寿命': ' lifespan ',
 '传感器': ' sensor ', '异常': ' anomaly abnormal ', '分享': ' share ', '家人': ' family members ', '家里人': ' family members ',
 '删除': ' delete deleted ', '删掉': ' delete deleted ', '日志': ' log upload ', '上传': ' upload ', '过充': ' battery protection ',
 '保护': ' protection ', '温度': ' temperature ', '出奶': ' milk output ', '缺水': ' insufficient water ', '顽固': ' stubborn ',
 '污渍': ' stains ', '漏掉': ' misses missing ', '柜子': ' cabinet ', '家具': ' furniture ', '烫': ' burn ', '皮肤': ' skin ',
 '断开': ' disconnect reconnect ', '连不回': ' reconnect ', '节奏': ' rhythm ', '坏了': ' broken ', '断电': ' power off ',
 '回不了': ' return failed ', '不亮': ' not working light ', '没反应': ' stopped working ', '拖地效果': ' mopping results ',
 '开关': ' power ', '分享给': ' share ', '多时少': ' unstable ', '不稳定': ' unstable ', '吸不出': ' little no output ',
 '离线': ' offline ', '撞': ' collide bump ', '吵': ' noise loud ', '倒计时': ' countdown ', '不动': ' unchanged ',
 '碰': ' collide bump ', '灯': ' light ', '用多久': ' battery last ', '能用多久': ' battery last ',
 '电量': ' battery ', '喇叭罩': ' flange size ', '罩杯': ' flange ', '尺寸': ' size ', '多大': ' size ',
 '人脸识别': ' face recognition ', '人脸': ' face ', '识别': ' recognition ', '认不出': ' recognition ',
 '裂开': ' broke crack ', '裂': ' broke crack ', '积水': ' excessive water ', '湿漉漉': ' damp drying ',
 '干不透': ' drying ', '好处': ' benefits ', '家庭中心': ' homebase station ', '边充边用': ' while charging ',
 '一边充电': ' while charging ', '充电时': ' while charging ', '接到': ' connect ', '画质': ' resolution ',
 '摄像': ' ', '突然': ' suddenly ', '完全': ' completely ', '工作': ' working ', '掉得': ' drains ',
}
_TR_KEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {
 'nonstop': 'continuous', 'continuously': 'continuous', 'barely': 'weak', 'weakens': 'weak', 'weaker': 'weak',
 'drain': 'drains', 'fails': 'fail', 'failed': 'fail', 'failing': 'fail', 'stretch': 'elastic', 'stretches': 'elastic',
 'streak': 'streaks', 'smells': 'smell', 'odor': 'odour', 'stinks': 'smell', 'musty': 'smell', 'damp': 'smell',
 'trapped': 'trapped', 'stuck': 'trapped', 'losing': 'communication', 'contact': 'communication', 'talk': 'communication',
 'upgrade': 'update', 'picks': 'clean', 'pick': 'clean', 'cleaning': 'clean', 'cleans': 'clean', 'dirty': 'dirty',
 'sd': 'memory', 'microsd': 'memory', 'card': 'card', 'dry': 'drying', 'dries': 'drying', 'dried': 'drying',
 'blinking': 'light', 'flashing': 'light', 'battery': 'battery', 'power': 'power', 'powers': 'power',
 'homekit': 'alexa', 'google': 'alexa', 'assistant': 'alexa', 'voice': 'alexa', 'broken': 'error',
 'factory': 'reset', 'restore': 'reset', 'notifications': 'notification', 'alerts': 'notification', 'alert': 'notification',
 'pairing': 'add', 'pair': 'add', 'adding': 'add', 'added': 'add', 'scan': 'qr', 'scanning': 'qr', 'blur': 'blurry',
 'fuzzy': 'blurry', 'dark': 'night', 'footage': 'recording', 'film': 'recording', 'video': 'recording', 'clips': 'recording',
 'record': 'recording', 'records': 'recording', 'recorded': 'recording', 'long': 'last', 'lasts': 'last',
 'suction': 'suction', 'strong': 'suction', 'edges': 'wall', 'edge': 'wall', 'walls': 'wall', 'corners': 'corner',
 'cabinets': 'cabinet', 'chairs': 'obstacle', 'mopping': 'mop', 'mops': 'mop',
 'died': 'stopped', 'dead': 'stopped', 'deleted': 'delete', 'removed': 'delete', 'disappeared': 'delete',
 'disappearing': 'delete', 'disappear': 'delete', 'vanish': 'delete', 'vanishing': 'delete',
 'skipping': 'misses', 'skips': 'misses', 'skip': 'misses', 'missed': 'misses', 'miss': 'misses', 'missing': 'misses',
 'abnormality': 'anomaly', 'abnormal': 'anomaly', 'sensors': 'sensor', 'grimy': 'dirty', 'excess': 'excessive',
 'overcharge': 'protection', 'overcharging': 'protection', 'hot': 'burn', 'burns': 'burn', 'scalding': 'burn',
 'sharing': 'share', 'shared': 'share', 'logs': 'log',
 'soaked': 'drying', 'wet': 'drying', 'moist': 'drying', 'bumps': 'collide', 'bump': 'collide', 'bumping': 'collide',
 'collides': 'collide', 'hits': 'collide', 'crashes': 'collide', 'dock': 'station', 'base': 'station',
 'offline': 'offline', 'unplugged': 'offline', 'rapidly': 'fast', 'quickly': 'fast', 'unstable': 'unstable',
 'shutting': 'power', 'shuts': 'power', 'disconnection': 'disconnect', 'dropping': 'disconnect',
 'louder': 'noise', 'loud': 'noise', 'noisy': 'noise', 'sound': 'noise', 'water': 'water',
 'upload': 'upload', 'send': 'upload', 'sending': 'upload',
 'warming': 'heat', 'warm': 'heat', 'warmer': 'heat', 'homebase': 'station', 'cracked': 'broke', 'crack': 'broke',
 'broke': 'broke', 'recognise': 'recognition', 'recognize': 'recognition', 'recognized': 'recognition',
 'detect': 'recognition', 'tank': 'tank', 'holder': 'tank', 'reservoir': 'tank',
}
SHORT = {'ap', 'qr', 'app', 'pc', 'tv', 'sd', 'ir', 'uv', 'wi', '4k'}

_tok = re.compile(r'[a-z0-9]+')
_cache = {}

QDOM = {
 'vac': ['扫地', '拖地', '机器人', '基站', '集尘', '回充', '充电座', '拖布', '滚刷', '边刷', '地毯', 'vacuum', 'robot',
         'mopping', ' mop', 'roller', 'base station', 'dust bag'],
 'pump': ['吸奶', '乳', '喇叭罩', 'breast', 'milk', 'flange', 'nipple'],
 'cam': ['摄像', '监控', 'camera', 'solocam', 'eufycam'],
}
TDOM = {
 'vac': re.compile(r'robot|vacuum|omni|mop|base station|clean', re.I),
 'pump': re.compile(r'pump|breast', re.I),
 'cam': re.compile(r'solocam|eufycam|camera', re.I),
}


def stem(w):
    if w in SYN:
        w = SYN[w]
    if len(w) > 4 and w.endswith('ing'):
        w = w[:-3]
    elif len(w) > 3 and w.endswith('ed'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    w = SYN.get(w, w)
    if len(w) > 6 and not w.isdigit():
        w = w[:6]
    return w


def term_list(text):
    text = text.lower()
    for zh in _TR_KEYS:
        if zh in text:
            text = text.replace(zh, TRANSLATIONS[zh])
    out = []
    for w in _tok.findall(text):
        if w in STOP or re.fullmatch(r't\d{4}[a-z0-9]*', w):
            continue
        w = stem(w)
        if w in STOP or (len(w) < 3 and w not in SHORT and not w.isdigit()):
            continue
        out.append(w)
    return out


def terms(text):
    return set(term_list(text))


def bigrams(lst):
    return {(lst[i], lst[i + 1]) for i in range(len(lst) - 1)}


def build(pn, sources):
    key = (id(sources), len(sources), pn)
    if key in _cache:
        return _cache[key]
    docs = []
    df = {}
    cnt = {k: 0 for k in TDOM}
    for sid, row in sources.items():
        if pn not in row['PN'].split(';'):
            continue
        tl = term_list(row['Title'])
        t = set(tl)
        c = terms(row['Content'][:1500]) - t
        docs.append((sid, t, c, row['Title'], bigrams(tl)))
        for k, r in TDOM.items():
            if k == 'vac':
                if re.search(r'robot|vacuum|omni|mop', row['Title'], re.I):
                    cnt[k] += 1
            elif r.search(row['Title']):
                cnt[k] += 1
        for w in t | c:
            df[w] = df.get(w, 0) + 1
    dom = max(cnt, key=cnt.get) if docs and max(cnt.values()) > 0 else None
    idx = (docs, df, dom)
    if len(_cache) > 50:
        _cache.clear()
    _cache[key] = idx
    return idx


def query_domains(text):
    low = ' ' + text.lower()
    return {k for k, ws in QDOM.items() if any(w in low for w in ws)}


def retrieve(pn, text, sources, limit=3):
    docs, df, dom = build(pn, sources)
    if not docs:
        return []
    qd = query_domains(text)
    if dom and qd and dom not in qd:
        return []
    n = len(docs)
    codes = set(c.upper() for c in re.findall(r'(?<![A-Za-z0-9])(\d{4}|E[A-Z0-9]{3})(?![A-Za-z0-9])', text, re.I)
                if re.search(r'\d', c) and not re.fullmatch(r'(19|20)\d\d', c))
    qlist = term_list(text)
    if codes:
        pats = [re.compile(r'(?<![A-Z0-9])' + re.escape(code) + r'(?![A-Z0-9])', re.I) for code in codes]
        hit = [sid for sid, t, c, title, bg in docs if any(p.search(title) for p in pats)]
        if hit:
            if len(hit) > 1:
                q = set(qlist)
                hit.sort(key=lambda s: -len(q & terms(sources[s]['Title'])))
            return hit[:limit]
        chit = [sid for sid, t, c, title, bg in docs
                if any(p.search(sources[sid]['Content']) for p in pats)]
        if chit:
            q = set(qlist)
            chit.sort(key=lambda s: -len(q & terms(sources[s]['Title'])))
            return chit[:limit]
        return []
    q = {x for x in set(qlist) if not (x.isdigit() and len(x) == 4)}
    if not q:
        return []
    w = {x: math.log(1 + (n + 1) / (df.get(x, 0) + 0.5)) for x in q}
    known = {x: v for x, v in w.items() if x in df}
    if not known:
        return []
    total = sum(known.values()) + 0.25 * (sum(w.values()) - sum(known.values()))
    if sum(known.values()) / (sum(w.values())) < 0.2:
        return []
    qbg = bigrams([x for x in qlist if x in q])
    scored = []
    for sid, t, c, title, bg in docs:
        th = sum(w[x] for x in known if x in t)
        ch = sum(w[x] for x in known if x in c)
        if th + ch == 0:
            continue
        cov = (th + 0.6 * ch) / total
        prec = th / (sum(math.log(1 + (n + 1) / (df.get(x, 0) + 0.5)) for x in t) + 1e-9)
        bonus = 0.12 * len(qbg & bg) / max(1, len(qbg)) if qbg else 0.0
        score = cov + 0.15 * prec + 0.1 * th / total + bonus
        scored.append((score, cov, sid))
    if not scored:
        return []
    scored.sort(reverse=True)
    top = scored[0][0]
    if scored[0][1] < 0.22:
        return []
    return [sid for s, cv, sid in scored[:limit] if s >= 0.65 * top and cv >= 0.18]
