"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this that eufy pro omni robot vacuum
breast pump anker please how does can s1 t2080 t8d04 me we you your in at be been am was were why when which there
will would could not no any get gets got keep keeps still just from as by so but have has had up out about into then
than too very really seem seems something wrong normal need want like also its it's dont don't doesn doesn't cant
camera solocam s340 e25 e28 c20 s4 cannot all one two much many even anymore again own way
no matter whatever make makes work works working suddenly won come comes tell acting around'''.split())

TRANSLATIONS = {
 '固件': ' firmware ', '更新': ' update ', '升级': ' update ', '地图': ' map ', '噪音': ' noise ', '异响': ' noise ',
 '噪声': ' noise ', '漏水': ' water leak ', '滤网': ' filter ', '重置': ' reset ', '恢复出厂': ' reset factory ',
 '序列号': ' serial number ', '不出水': ' no water ', '烘干': ' drying dry ', '续航': ' battery last ',
 '电池': ' battery ', '充电': ' charging charge ', '无法开机': ' power on ', '开机': ' power on ', '连接': ' connect ',
 '摄像头': ' ', '模糊': ' blurry ', '录像': ' recording record ', '回充': ' return station ', '错误码': ' error ',
 '清洗': ' clean ', '消毒': ' sterilize ', '自定义': ' custom ', '吸乳节奏': ' pumping rhythm ', '吸奶节奏': ' rhythm custom ',
 '节奏': ' rhythm ', '自己的': ' custom ', '保存': ' save ', '设置': ' set setup ',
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
 '通信': ' communication ', '通讯': ' communication ', '按住': ' press hold button ', '按键': ' button control ', '同时': ' ',
 '怎么用': ' control use ', '安装': ' install ', '蓝牙': ' bluetooth ', 'wifi': ' wifi ', '网络': ' wifi network ',
 '无法': ' cannot ', '不能': ' cannot ',
 '怎么办': ' ', '怎么': ' ', '地毯': ' carpet ', '清扫': ' clean ', '打扫': ' clean ', '扫地': ' clean ', '声音': ' sound audio ',
 '防水': ' waterproof ', '保修': ' warranty ', '配件': ' accessories ', '耗材': ' consumables ', '寿命': ' lifespan ',
 '人脸': ' face recognition ', '识别': ' recognition ', '认不出': ' recognition ', '尺寸': ' size ', '大小': ' size ',
 '喇叭罩': ' flange ', '喇叭': ' flange ', '温度': ' temperature ', '删除': ' delete ', '丢失': ' delete ',
 '过充': ' overcharge protection ', '保护': ' protection ', '烫': ' burn hot ', '皮肤': ' skin ', '掉线': ' disconnect wifi ',
 '断开': ' disconnect ', '离线': ' offline ', '漏掉': ' misses spots ', '漏扫': ' misses spots ', '没反应': ' stopped working ',
 '不亮': ' light not ', '不工作': ' stopped working ', '用多久': ' battery last ', '多久': ' long last ', '尺码': ' size ',
 '噪': ' noise ', '吵': ' noise loud ', '电机': ' motor ', '轮': ' wheel ', '报错': ' error ', '异常': ' abnormal ',
 '只吸尘': ' vacuum only ', '不拖地': ' no mop ', '回不了': ' return failed ', '找不到': ' cannot find ',
 '关机': ' power off ', '自动关机': ' power off ', '频繁': ' frequent ', '兼容': ' compatible work ', '支持': ' support ',
 '保险': ' insurance ', '报销': ' insurance covered ', '出奶量': ' milk output ', '出奶': ' milk output ', '奶量': ' milk output ',
 '母乳': ' milk ', '奶': ' milk ', '出水': ' dispense water ', '不出': ' no ', '滚筒': ' roller ', '完全': ' completely ',
 '彻底': ' completely ', '死机': ' stopped ', '不稳定': ' unstable ', '时多时少': ' unstable ', '撞': ' collide bump ',
 '碰撞': ' collide bump ', '传感器': ' sensor ', '返修': ' repair ', '维修': ' repair ', '曲线': ' curve ',
 '干不透': ' drying damp not ', '湿漉漉': ' damp ', '潮湿': ' damp ', '日志': ' log ', '顽固': ' stubborn ', '污渍': ' stains ',
 '过多': ' excessive ', '太多': ' excessive ', '积水': ' excessive water ', '裂开': ' broke ', '裂': ' broke ',
 '缺水': ' insufficient water ', '风机': ' fan ', '语音提示': ' audible alert ', '语音': ' voice ',
}
_ZH = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {
 'nonstop': 'continuous', 'continuously': 'continuous', 'barely': 'weak', 'weakens': 'weak', 'weaker': 'weak',
 'drain': 'drains', 'fails': 'fail', 'failed': 'fail', 'failing': 'fail', 'stretch': 'elastic', 'stretches': 'elastic',
 'streak': 'streaks', 'smells': 'smell', 'odor': 'odour', 'stinks': 'smell', 'musty': 'smell',
 'trapped': 'trapped', 'stuck': 'trapped', 'losing': 'communication', 'contact': 'communication', 'talk': 'communication',
 'upgrade': 'update', 'picks': 'clean', 'pick': 'clean', 'cleaning': 'clean', 'cleans': 'clean', 'dirty': 'dirty',
 'grimy': 'dirty', 'dock': 'station', 'docks': 'station', 'dusty': 'dirty', 'filthy': 'dirty',
 'collides': 'collide', 'colliding': 'collide', 'collided': 'collide', 'collid': 'collide', 'collision': 'collide',
 'sd': 'memory', 'microsd': 'memory', 'card': 'card', 'dry': 'drying', 'dries': 'drying', 'dried': 'drying',
 'blinking': 'light', 'flashing': 'light', 'battery': 'battery', 'power': 'power', 'powers': 'power',
 'homekit': 'alexa', 'google': 'alexa', 'assistant': 'alexa', 'voice': 'alexa', 'broken': 'error',
 'factory': 'reset', 'restore': 'reset', 'notifications': 'notification', 'alerts': 'notification', 'alert': 'notification',
 'pairing': 'add', 'pair': 'add', 'adding': 'add', 'added': 'add', 'scan': 'qr', 'scanning': 'qr', 'blur': 'blurry',
 'fuzzy': 'blurry', 'dark': 'night', 'footage': 'recording', 'film': 'recording', 'video': 'recording', 'clips': 'recording',
 'record': 'recording', 'records': 'recording', 'recorded': 'recording', 'long': 'last', 'lasts': 'last',
 'suction': 'suction', 'strong': 'suction', 'edges': 'wall', 'edge': 'wall', 'walls': 'wall', 'corners': 'corner',
 'cabinets': 'cabinet', 'chairs': 'obstacle', 'mopping': 'mop', 'mops': 'mop',
 'reconnect': 'connect', 'connection': 'connect', 'connected': 'connect', 'connecting': 'connect', 'connects': 'connect',
 'disconnect': 'connect', 'disconnection': 'connect', 'disconnected': 'connect', 'dropping': 'connect', 'dropped': 'connect',
 'offline': 'offline', 'online': 'offline', 'wi': 'wifi', 'shutting': 'off', 'shuts': 'off', 'deleted': 'delete',
 'deleting': 'delete', 'disappearing': 'delete', 'disappear': 'delete', 'disappears': 'delete', 'missing': 'delete',
 'hot': 'burn', 'burns': 'burn', 'burning': 'burn', 'burned': 'burn', 'scald': 'burn', 'scalds': 'burn',
 'recognize': 'recognition', 'recognise': 'recognition', 'recognizes': 'recognition', 'recognized': 'recognition',
 'recognizing': 'recognition', 'identify': 'recognition', 'faces': 'face', 'rugs': 'carpet', 'rug': 'carpet',
 'carpets': 'carpet', 'charger': 'charge', 'charges': 'charge', 'charged': 'charge', 'charging': 'charge',
 'loud': 'noise', 'noisy': 'noise', 'noises': 'noise', 'louder': 'noise', 'buzzing': 'noise', 'sounds': 'sound',
 'unresponsive': 'stopped', 'dead': 'stopped', 'frozen': 'stopped', 'temperature': 'temperature', 'warm': 'heating',
 'sizes': 'size', 'dimensions': 'size', 'compatible': 'work', 'compatibility': 'work', 'integrate': 'work',
 'died': 'stopped', 'dies': 'stopped', 'die': 'stopped', 'respond': 'stopped', 'responding': 'stopped',
 'crash': 'collide', 'crashes': 'collide', 'bumping': 'collide', 'bumps': 'collide', 'bump': 'collide',
 'hits': 'collide', 'hitting': 'collide', 'insured': 'insurance', 'reimburse': 'insurance', 'reimbursed': 'insurance',
 'repair': 'repair', 'unstable': 'unstable', 'inconsistent': 'unstable', 'fluctuates': 'unstable',
 'buttons': 'button', 'controls': 'control', 'stains': 'stain', 'stubborn': 'stubborn', 'logs': 'log',
 'cracked': 'broke', 'crack': 'broke', 'cracks': 'broke', 'broke': 'broke', 'tank': 'tank', 'holder': 'tank',
}
SHORT = {'ap', 'qr', 'app', 'pc', 'tv', 'sd', 'ir', 'uv', 'wi'}

# product-category cues: (regex on the query, regex on the product's titles)
CATS = [
 (re.compile(r'吸奶器|breast ?pump|乳头|nipple|母乳|milk|奶|充电盒|喇叭|flange|吸奶'), re.compile(r'pump|milk|nipple|flange')),
 (re.compile(r'扫地机|机器人|\brobot|vacuum|拖地|\bmop|基座|地毯|carpet'), re.compile(r'robot|vacuum|mop|carpet')),
 (re.compile(r'摄像头|camera|solocam|录像|security cam'), re.compile(r'camera|solocam')),
]

_tok = re.compile(r'[a-z0-9]+')
_cache = {}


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
    return SYN.get(w, w)


def terms(text):
    text = text.lower()
    for zh in _ZH:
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


def build(pn, sources):
    key = (id(sources), len(sources), pn)
    if key in _cache:
        return _cache[key]
    docs = []
    df = {}
    titles = []
    for sid, row in sources.items():
        if pn not in row['PN'].split(';'):
            continue
        t = set(terms(row['Title']))
        c = set(terms(row['Content'][:1500])) - t
        full = (row['Title'] + ' ' + row['Content']).upper()
        docs.append((sid, t, c, row['Title'], full))
        titles.append(row['Title'].lower().replace('water pump', ' '))
        for w in t | c:
            df[w] = df.get(w, 0) + 1
    need = max(2, 0.1 * len(titles))
    own = [sum(1 for tt in titles if tp.search(tt)) >= need for _, tp in CATS]
    idx = (docs, df, own)
    if len(_cache) > 50:
        _cache.clear()
    _cache[key] = idx
    return idx


def foreign(text, own):
    q = text.lower()
    for s in ('water pump', '污水泵', '水泵'):
        q = q.replace(s, ' ')
    hits = [bool(qp.search(q)) for qp, _ in CATS]
    if any(h and o for h, o in zip(hits, own)):
        return False
    return any(h and not o for h, o in zip(hits, own))


def _dedupe(ids, sources, limit):
    out = []
    seen = set()
    for s in ids:
        t = sources[s]['Title'].strip().lower()
        if t in seen:
            continue
        seen.add(t)
        out.append(s)
        if len(out) >= limit:
            break
    return out


def retrieve(pn, text, sources, limit=3):
    docs, df, own = build(pn, sources)
    if not docs:
        return []
    if foreign(text, own):
        return []
    n = len(docs)
    codes = set(c.upper() for c in re.findall(r'(?<![A-Za-z0-9])(\d{4}|E[A-Z0-9]{3})(?![A-Za-z0-9])', text, re.I)
                if re.search(r'\d', c) and not re.fullmatch(r'(19|20)\d\d', c))
    if codes:
        pats = [re.compile(r'(?<![A-Z0-9])' + re.escape(code) + r'(?![A-Z0-9])', re.I) for code in codes]
        hit = [sid for sid, t, c, title, full in docs if any(p.search(title) for p in pats)]
        if hit:
            if len(hit) > 1:
                q = set(terms(text))
                hit.sort(key=lambda s: -len(q & set(terms(sources[s]['Title']))))
            return _dedupe(hit, sources, limit)
        # a specific code that appears nowhere for this product: unanswerable
        if not any(p.search(full) for _, _, _, _, full in docs for p in pats):
            return []
    q = set(terms(text))
    q = {w for w in q if not (w.isdigit() and (len(w) == 4 or w not in df))}
    if not q:
        return []
    w = {x: math.log(1 + (n + 1) / (df.get(x, 0) + 0.5)) for x in q}
    known = {x: v for x, v in w.items() if x in df}
    if not known:
        return []
    known_total = sum(known.values())
    unknown_total = sum(w.values()) - known_total
    total = known_total + 0.15 * unknown_total
    if known_total / total < 0.3:
        return []
    scored = []
    for sid, t, c, title, full in docs:
        th = sum(w[x] for x in q if x in t)
        ch = sum(w[x] for x in q if x in c)
        if th == 0 and ch / total < 0.6:
            continue
        cov = (th + 0.4 * ch) / total
        prec = th / (sum(math.log(1 + (n + 1) / (df.get(x, 0) + 0.5)) for x in t) + 1e-9)
        score = cov + 0.15 * prec
        scored.append((score, cov, sid))
    if not scored:
        return []
    scored.sort(reverse=True)
    top = scored[0][0]
    if scored[0][1] < 0.22:
        return []
    ids = [sid for s, cv, sid in scored if s >= 0.6 * top and cv >= 0.2]
    return _dedupe(ids, sources, limit)
