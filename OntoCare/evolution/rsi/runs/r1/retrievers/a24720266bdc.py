"""Knowledge retrieval: find the entries for one product that answer a customer question.

Indexes Title, Content and the customer-style Questions field (English stems, plus
CJK character bigrams and a Chinese->English glossary) and ranks by normalised
query coverage.  Only entries whose PN contains the requested product are ever
returned; an empty list is returned when nothing fits.
"""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong something thing issue problem happen happens doesn t don does do did has have had which who
whom solocam camera e25 e28 c20 s340 want need seems seem like using use used try after before again
anymore never always stops stop much many act acts acting hold dont know mean means exactly actually'''.split())

TRANSLATIONS = {
 '固件': 'firmware', '更新': 'update', '地图': 'map', '噪音': 'noise', '异响': 'noise', '怪声': 'abnormal noise',
 '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory', '序列号': 'serial number',
 '不出水': 'no water', '烘干': 'dry drying', '续航': 'battery last', '充电座': 'base station charging',
 '充电': 'charging', '无法开机': 'cannot power on', '连接': 'connect', '摄像头': 'camera', '模糊': 'blurry',
 '录像': 'recording', '录制': 'recording', '回充': 'return station', '错误码': 'error', '清洗': 'clean',
 '消毒': 'sterilize', '自定义': 'custom', '吸乳节奏': 'pumping rhythm custom', '设置': 'setting',
 '添加': 'adding add app', '二维码': 'qr code', '太阳能': 'solar', '电池': 'battery', '吸力': 'suction',
 '拖地': 'mopping mop', '拖布': 'mop', '水痕': 'streaks', '条纹': 'streaks', '地毯': 'carpet',
 '边刷': 'side brush', '滚刷': 'roller brush', '吸奶器': 'pump', '加热': 'heating', '乳头': 'nipples',
 '弹性': 'elastic', '语音助手': 'alexa google assistant smart home', '第三方': '3rd-party smart home',
 '通知': 'notifications', '推送': 'notifications', '熟人': 'familiar face', '存储卡': 'memory card',
 '内存卡': 'memory card', '墙边': 'walls corners', '墙角': 'walls corners', '角落': 'corners',
 '基站': 'base station', '集尘袋': 'dust bag', '卡住': 'trapped', '被困': 'trapped', '脏': 'dirty',
 '吸尘': 'vacuums', '差别': 'difference', '区别': 'difference', '全天': '24/7 continuous',
 '连续录': 'continuous recording', '手机': 'app', '倒计时': 'countdown', '通信': 'communication',
 '水箱': 'water tank', '不工作': 'stop working completely', '续': 'last', '多久': 'how long',
 '使用时间': 'last', '按键': 'button', '同时按': 'button', '无法': 'cannot', '失败': 'fails',
 '声音': 'audio noise', '清扫': 'cleaning', '打扫': 'cleaning', '扫地机': 'vacuum', '清洁': 'cleaning',
 '吸不干净': 'poor cleaning weak suction', '漏扫': 'poor cleaning', '地板': 'floor',
 '指示灯': 'indicator light', '喇叭口': 'flange', '接触点': 'contact point', '夜视': 'night vision',
 '夜间': 'night', '晚上': 'night', '画面': 'image', '保险': 'insurance', '柜子': 'cabinet',
 '只吸尘': 'vacuum only', '厚地毯': 'carpet', '离线': 'offline', '重新连': 'reconnect connect',
 '连不上': 'connect fail', '上网': 'wifi', '分辨': 'recognize', '识别': 'recognize', '一边': 'while',
 '电量': 'battery level', '异常': 'abnormal', '传感器': 'sensor', '保养': 'maintenance',
 '耗材': 'accessories', '清洁液': 'cleaning solution', '购买': 'buy purchase', '价格': 'price',
 '保修': 'warranty', '退货': 'return refund', '曲线': 'curve', '节奏': 'rhythm',
 '过充': 'overcharge battery protection', '保护': 'protection', '烫': 'burn hot', '皮肤': 'skin',
 '断电': 'power off', '断开': 'disconnect', '删除': 'deleted', '删掉': 'deleted', '开机': 'power on',
 '关机': 'power off', '闪': 'flashing', '红色': 'red', '日志': 'log', '升级': 'update upgrade',
 '洗拖布': 'mop washing', '报错': 'error', '故障': 'error fault', '撞': 'collide bump',
 '障碍': 'obstacles', '出水': 'water', '水泵': 'water pump', '安装': 'install', '耗电': 'battery power',
 '功能': 'feature', '怎么用': 'how use', '怎么开': 'how turn on', '开启': 'turn on', '关闭': 'turn off',
 '卡顿': 'lag', '不亮': 'not light', '没反应': 'no response', '不动': 'not moving', '过热': 'overheat',
 '发烫': 'hot burn', '吵': 'noise loud', '嗡嗡': 'noise', '缺水': 'insufficient water',
 '顽固': 'stubborn', '污渍': 'stains', '出奶': 'milk output', '吸不出': 'no suction milk',
 '往下掉': 'drain dropping', '掉电': 'drain', '太阳能板': 'solar panel', '完全': 'completely',
 '突然': 'suddenly', '次数': 'sessions', '坏了': 'broken', '破裂': 'broke', '裂': 'broke',
 # --- broader, product-agnostic vocabulary ---
 '分享': 'share', '家人': 'family', '家里人': 'family', '家庭成员': 'family member', '一起': 'together',
 '意思': 'meaning', '臭': 'smell odour', '臭味': 'smell odour', '异味': 'odour smell',
 '气味': 'odour smell', '潮湿': 'damp wet', '受潮': 'damp', '湿': 'wet damp', '湿漉漉': 'wet damp',
 '发霉': 'musty moldy', '霉味': 'musty', '霉': 'musty', '积水': 'water puddle', '地面': 'floor',
 '地上': 'floor', '瓷砖': 'tile', '自清洁': 'self cleaning', '滚筒': 'roller', '脏水': 'dirty water',
 '洗净': 'clean', '分辨率': 'resolution', '画质': 'resolution quality', '清晰': 'resolution clear',
 '座子': 'base', '周围': 'around', '附近': 'around', '旁边': 'around', '通讯': 'communication',
 '便携': 'portable', '部件': 'part', '干透': 'dry', '不干': 'not dry', '好处': 'benefit',
 '接入': 'connect', '接到': 'connect', '连上': 'connect', '一直': 'continuous', '连续': 'continuous',
 '持续': 'continuous', '24小时': '24/7', '按住': 'press hold', '按下': 'press', '消失': 'deleted disappear',
 '正常': 'normal', '多长时间': 'how long', '多长': 'how long', '说明书': 'manual', '步骤': 'steps',
}
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)
_TR_RE = re.compile('|'.join(re.escape(k) for k in _TKEYS))
_CJK_RE = re.compile(r'[\u4e00-\u9fff]')
_CJK_SEG = re.compile(r'[\u4e00-\u9fff]+')
_MODEL = re.compile(r'[te]\d{4}[a-z0-9]*|s\d{3}')
_COMPOUNDS = {'homebase': ' home base ', 'homekit': ' home kit ', 'smartthings': ' smart things ',
              'doorbell': ' door bell '}

SYN = {'charg': 'charg', 'charge': 'charg', 'drain': 'drain', 'fail': 'fail', 'stuck': 'trapped',
       'trap': 'trapped', 'communicat': 'communication', 'qr': 'qr', 'abnormal': 'abnormal',
       'dirty': 'dirty', 'streak': 'streaks', 'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa',
       'power': 'power', 'weak': 'weak', 'warm': 'heat', 'warming': 'heat', 'heat': 'heat',
       'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty', 'filthy': 'dirty', 'reconnect': 'connect',
       'disconnect': 'connect', 'anomaly': 'abnormal', 'abnormality': 'abnormal', 'insur': 'insurance',
       'insurance': 'insurance', 'cabinet': 'cabinet', 'furniture': 'cabinet', 'dark': 'night',
       'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet', 'carpets': 'carpet', 'battery': 'battery',
       'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last', 'upgrad': 'update', 'upgrade': 'update',
       'delet': 'delet', 'deleted': 'delet', 'disappear': 'delet', 'disappears': 'delet',
       'vanish': 'delet', 'gone': 'delet', 'bump': 'collide', 'collid': 'collide', 'collide': 'collide',
       'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge', 'overcharge': 'overcharge',
       'rhythm': 'rhythm', 'exception': 'abnormal', 'hotter': 'burn', 'died': 'stop', 'dead': 'stop',
       'broken': 'broke', 'cracked': 'broke', 'crack': 'broke', 'holder': 'tank', 'drains': 'drain',
       'offline': 'offline', 'odour': 'odour', 'odor': 'odour', 'smell': 'odour', 'smells': 'odour',
       'smelly': 'odour', 'stink': 'odour', 'damp': 'damp', 'musty': 'musty', 'moldy': 'musty',
       'mouldy': 'musty', 'share': 'share', 'sharing': 'share'}


def stem(w):
    if len(w) > 5 and w.endswith('ing'):
        w = w[:-3]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 4 and w.endswith('ed'):
        w = w[:-2]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 4 and w.endswith('es'):
        w = w[:-2]
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    if len(w) > 3 and w.endswith('e'):
        w = w[:-1]
    return SYN.get(w, w)


def translate(text):
    if not _CJK_RE.search(text):
        return text
    return _TR_RE.sub(lambda m: ' ' + TRANSLATIONS[m.group(0)] + ' ', text)


def _norm(text):
    t = text.lower()
    for k, v in _COMPOUNDS.items():
        if k in t:
            t = t.replace(k, v)
    return t


def tokens(text):
    """Stemmed english tokens (chinese translated first, compounds split)."""
    t = translate(text)
    out = []
    for w in re.findall(r'[a-z0-9]+', _norm(t)):
        if _MODEL.fullmatch(w):
            continue
        if w.isdigit() and len(w) < 4:
            continue
        if w in STOP:
            continue
        out.append(stem(w))
    return out


def zh_terms(text):
    out = set()
    for seg in _CJK_SEG.findall(text):
        if len(seg) == 1:
            out.add(seg)
            continue
        for i in range(len(seg) - 1):
            out.add(seg[i:i + 2])
    return out


def _bigrams(seq):
    return {frozenset((seq[i], seq[i + 1])) for i in range(len(seq) - 1) if seq[i] != seq[i + 1]}


GROUPS = [
    (('camera', 'cameras', 'solocam', 'doorbell', 'cam'), ('camera', 'cameras', 'solocam', 'cam', 'doorbell')),
    (('vacuum', 'vacuums', 'sweeper', 'robovac', 'robot', 'mop', 'mops', 'mopping', 'carpet', 'carpets'),
     ('vacuum', 'vacuums', 'robot', 'omni', 'mop', 'mopping', 'sweeper')),
    (('pump', 'pumps', 'pumping', 'breast', 'milk', 'nipple', 'nipples', 'flange', 'lactation'),
     ('pump', 'pumps', 'pumping', 'breast', 'milk')),
]

_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]
    rows = []
    tokcount = {}
    for sid, row in sources.items():
        try:
            if pn not in str(row.get('PN', '')).split(';'):
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            questions = row.get('Questions', '')
            if isinstance(questions, (list, tuple)):
                questions = ' '.join(str(q) for q in questions)
            questions = str(questions or '')
        except Exception:
            continue
        tl = _norm(title)
        ql = _norm(questions)
        cl = _norm(content[:6000])
        tseq = tokens(title)
        qseq = tokens(questions)
        T = set(tseq) | zh_terms(title)
        Q = set(qseq) | zh_terms(questions)
        C = set(tokens(content[:6000])) | zh_terms(content[:6000])
        rows.append({
            'id': sid, 'T': T, 'Q': Q, 'C': C,
            'type': _title_type(tl),
            'raw': frozenset(re.findall(r'[a-z0-9]+', tl)),
            'big': _bigrams(tseq + qseq),
            'blob': (tl + ' ' + ql + ' ' + cl)[:20000],
        })
        for w in set(re.findall(r'[a-z]+', tl)):
            tokcount[w] = tokcount.get(w, 0) + 1
    n = len(rows) or 1
    df = {}
    for r in rows:
        for w in r['T'] | r['Q'] | r['C']:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    _cache.clear()
    _cache[key] = (rows, idf, tokcount, n)
    return _cache[key]


def _guard_ok(low, tokcount, n):
    q = set(re.findall(r'[a-z]+', low.replace('water pump', ' ')))
    matched = 0
    for qwords, twords in GROUPS:
        if q & set(qwords):
            matched += 1
            cnt = max([tokcount.get(w, 0) for w in twords] or [0])
            if cnt >= 2 and cnt >= 0.08 * n:
                return True
    return matched == 0


def _title_type(title):
    t = title.strip().lower()
    if t.startswith('how long'):
        return 'long'
    if t.startswith('why'):
        return 'why'
    if t.startswith('how '):
        return 'how'
    if t.startswith(('can ', 'does ', 'do ', 'is ', 'are ', 'will ', 'should ')):
        return 'can'
    return ''


def _qtype(text):
    low = text.lower()
    if re.search(r'how long|how many hours|多久|多长时间|多长', low):
        return 'long'
    if re.search(r'\bwhy\b|为什么|为啥', low):
        return 'why'
    if re.search(r'how (do|does|can|to|should)|怎么|如何|怎样', low):
        return 'how'
    if re.search(r'\b(can|could)\b|能否|能不能|可不可以|可以吗', low):
        return 'can'
    return ''


def _codes(text):
    out = []
    for m in re.finditer(r'(?:错误码|故障码|error(?:\s*code)?|warning|alert|code)\s*[:：]?\s*(\d{3,4})',
                         text, re.I):
        out.append(m.group(1))
    if out:
        return out
    for m in re.finditer(r'(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9%])', text):
        v = m.group(1)
        if v[:2] in ('19', '20'):
            continue
        out.append(v)
    return out


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []
        text = str(text)
        rows, idf, tokcount, n = _index(pn, sources)
        if not rows:
            return []
        low = translate(text).lower()
        if not _guard_ok(low, tokcount, n):
            return []
        qseq = tokens(text)
        q = {w for w in qseq if w in idf}
        q |= {w for w in zh_terms(text) if w in idf}
        if not q:
            return []
        total = sum(idf[w] for w in q)
        if total <= 0:
            return []
        qb = _bigrams(qseq)
        qtype = _qtype(text)
        pnl = pn.lower()

        cand = rows
        codes = _codes(text)
        if codes:
            hit = [r for r in rows if any(c in r['blob'] for c in codes)]
            if hit:
                cand = hit
            else:
                return []

        scored = []
        for r in cand:
            T, Q, C = r['T'], r['Q'], r['C']
            val = 0.0
            nm = 0
            for w in q:
                if w in T:
                    val += idf[w]
                    nm += 1
                elif w in Q:
                    val += 0.95 * idf[w]
                    nm += 1
                elif w in C:
                    val += 0.35 * idf[w]
                    nm += 1
            if not nm:
                continue
            cov = val / total
            if qb and r['big']:
                cov *= 1 + 0.05 * min(3, len(qb & r['big']))
            if qtype and qtype == r['type']:
                cov *= 1.12
            if pnl in r['raw']:
                cov *= 1.06
            scored.append((cov, nm, r['id']))
        if not scored:
            return []
        scored.sort(key=lambda x: (-x[0], -x[1]))
        best, best_nm = scored[0][0], scored[0][1]
        if best < 0.20:
            return []
        if best_nm < 2 and best < 0.45:
            return []
        floor = max(0.20, 0.62 * best)
        return [sid for s, _nm, sid in scored[:limit] if s >= floor]
    except Exception:
        return []
