"""Knowledge retrieval for one product line.

The retriever indexes Title, Content and the curated Questions paraphrases.
It only returns entries whose PN list contains the requested product.
"""
import re
import math
import unicodedata

# True function words / form filler only.  Do not remove symptom words: IDF
# handles common product words, while stop words here would destroy meaning.
STOP = set('''
a an the is are was were be been being am do does did doing have has had having
can could will would should may might must
i me my mine myself you your yours yourself he him his she her hers it its itself
we us our ours they them their theirs
this that these those what which who whom whose when where why how if then than
so but and or nor not no yes
to of in on at by for with from as about into over under between through during
before after above below up down out off again further once
here there all any both each few more most other some such only own same too
very just also even still always never anymore
please hi hello dear thanks thank cannot
product name pn sn problem description push upload uploads images image order
receipt submit date source type ask us issue
get gets got getting need needs want wants seem seems like use used using
try tried trying happen happens happened mean means meant normal something thing
anything really actually exactly
'''.split())

TRANSLATIONS = {
    '固件': 'firmware', '更新': 'update', '地图': 'map', '噪音': 'noise',
    '异响': 'noise', '怪声': 'abnormal noise', '漏水': 'water leak',
    '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory',
    '序列号': 'serial number', '不出水': 'no water', '烘干': 'dry drying',
    '续航': 'battery last', '充电座': 'base station charging', '充电': 'charging',
    '无法开机': 'cannot power on', '连接': 'connect', '摄像头': 'camera',
    '模糊': 'blurry', '录像': 'recording', '录制': 'recording',
    '回充': 'return station', '错误码': 'error', '清洗': 'clean',
    '消毒': 'sterilize', '自定义': 'custom',
    '吸乳节奏': 'pumping rhythm custom', '设置': 'set', '添加': 'adding add app',
    '二维码': 'qr code', '太阳能': 'solar', '电池': 'battery', '吸力': 'suction',
    '拖地': 'mopping mop', '拖布': 'mop', '水痕': 'streaks',
    '条纹': 'streaks', '地毯': 'carpet', '边刷': 'side brush',
    '滚刷': 'roller brush', '吸奶器': 'pump', '加热': 'heating',
    '乳头': 'nipples', '弹性': 'elastic',
    '语音助手': 'alexa google assistant smart home',
    '第三方': '3rd-party smart home', '通知': 'notifications',
    '推送': 'notifications', '熟人': 'familiar face',
    '存储卡': 'memory card', '内存卡': 'memory card',
    '墙边': 'walls corners', '墙角': 'walls corners', '角落': 'corners',
    '基站': 'base station', '集尘袋': 'dust bag', '卡住': 'trapped',
    '被困': 'trapped', '脏': 'dirty', '吸尘': 'vacuums',
    '差别': 'difference', '区别': 'difference',
    '全天': '24/7 continuous', '连续录': 'continuous recording',
    '手机': 'app', '倒计时': 'countdown', '通信': 'communication',
    '水箱': 'water tank', '不工作': 'stop working completely', '续': 'last',
    '多久': 'how long', '使用时间': 'last', '按键': 'button',
    '同时按': 'button', '无法': 'cannot', '失败': 'fails',
    '声音': 'audio noise', '清扫': 'cleaning', '打扫': 'cleaning',
    '扫地机': 'vacuum', '清洁': 'cleaning',
    '吸不干净': 'poor cleaning weak suction', '漏扫': 'poor cleaning',
    '地板': 'floor', '指示灯': 'indicator light', '喇叭口': 'flange',
    '接触点': 'contact point', '夜视': 'night vision', '夜间': 'night',
    '晚上': 'night', '画面': 'image', '保险': 'insurance', '柜子': 'cabinet',
    '只吸尘': 'vacuum only', '厚地毯': 'carpet', '离线': 'offline',
    '重新连': 'reconnect connect', '连不上': 'connect fail', '上网': 'wifi',
    '分辨': 'recognize', '识别': 'recognize', '一边': 'while',
    '电量': 'battery level', '异常': 'abnormal', '传感器': 'sensor',
    '保养': 'maintenance', '耗材': 'accessories',
    '清洁液': 'cleaning solution', '购买': 'buy purchase', '价格': 'price',
    '保修': 'warranty', '退货': 'return refund', '曲线': 'curve',
    '节奏': 'rhythm', '过充': 'overcharge battery protection',
    '保护': 'protection', '烫': 'burn hot', '皮肤': 'skin',
    '断电': 'power off', '断开': 'disconnect', '删除': 'deleted',
    '删掉': 'deleted', '开机': 'power on', '关机': 'power off',
    '闪': 'flashing', '红色': 'red', '日志': 'log', '升级': 'update upgrade',
    '洗拖布': 'mop washing', '报错': 'error', '故障': 'error fault',
    '撞': 'collide bump', '障碍': 'obstacles', '出水': 'water',
    '水泵': 'water pump', '安装': 'install', '耗电': 'battery power',
    '功能': 'feature', '怎么用': 'how use', '怎么开': 'how turn on',
    '开启': 'turn on', '关闭': 'turn off', '卡顿': 'lag',
    '不亮': 'not light', '没反应': 'no response', '不动': 'not moving',
    '过热': 'overheat', '发烫': 'hot burn', '吵': 'noise loud',
    '嗡嗡': 'noise', '缺水': 'insufficient water', '顽固': 'stubborn',
    '污渍': 'stains', '出奶': 'milk output', '吸不出': 'no suction milk',
    '往下掉': 'drain dropping', '掉电': 'drain', '太阳能板': 'solar panel',
    '完全': 'completely', '突然': 'suddenly', '次数': 'sessions',
    '坏了': 'broken', '破裂': 'broke', '裂': 'broke',
}
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {
    'charg': 'charg', 'charge': 'charg', 'charger': 'charg',
    'drain': 'drain', 'drains': 'drain',
    'fail': 'fail', 'failure': 'fail', 'failed': 'fail',
    'stuck': 'trapped', 'trap': 'trapped',
    'communicat': 'communication', 'communication': 'communication',
    'abnormal': 'abnormal', 'anomaly': 'abnormal',
    'abnormality': 'abnormal', 'exception': 'abnormal',
    'dirty': 'dirty', 'grimy': 'dirty', 'dirt': 'dirty', 'filthy': 'dirty',
    'streak': 'streaks', 'streaks': 'streaks',
    'wall': 'wall', 'walls': 'wall', 'corner': 'corner', 'corners': 'corner',
    'alexa': 'alexa', 'power': 'power', 'weak': 'weak',
    'warm': 'heat', 'warming': 'heat', 'heat': 'heat', 'hot': 'heat',
    'hotter': 'heat', 'overheat': 'heat',
    'dock': 'station', 'station': 'station',
    'reconnect': 'connect', 'disconnect': 'connect', 'connect': 'connect',
    'connection': 'connect', 'connects': 'connect',
    'insur': 'insurance', 'insurance': 'insurance',
    'cabinet': 'cabinet', 'furniture': 'cabinet',
    'dark': 'night', 'night': 'night', 'nighttime': 'night',
    'blur': 'blurry', 'blurry': 'blurry',
    'rug': 'carpet', 'carpets': 'carpet', 'carpet': 'carpet',
    'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop', 'mop': 'mop',
    'lasts': 'last', 'last': 'last',
    'upgrad': 'update', 'upgrade': 'update', 'update': 'update',
    'delet': 'delete', 'bump': 'collide', 'collid': 'collide',
    'collide': 'collide', 'burn': 'burn',
    'overcharg': 'overcharge', 'overcharge': 'overcharge',
    'rhythm': 'rhythm', 'died': 'stop', 'dead': 'stop',
    'broken': 'broke', 'cracked': 'broke', 'crack': 'broke',
    'holder': 'tank', 'tank': 'tank', 'offline': 'offline',
    'odour': 'smell', 'odor': 'smell', 'smell': 'smell', 'smells': 'smell',
    'musty': 'musty', 'firmware': 'firmware', 'wifi': 'wifi',
    'wi': 'wifi', 'fi': 'wifi', 'qr': 'qr',
}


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
    for zh in _TKEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


_MODEL = re.compile(r'(?:[a-z]{1,2}\d{2,4}[a-z0-9]*|[a-z]\d[a-z]\d{2})')
_WORD_RE = re.compile(r'\w+', re.UNICODE)
_CJK_RUN_RE = re.compile(r'[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]+')
_CJK_CHAR_RE = re.compile(r'[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]')

_DATE_RE = re.compile(
    r'\b(?:19|20)\d{2}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{1,2}\b'
    r'|\b\d{1,2}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*(?:19|20)\d{2}\b'
)

# Strip generic support-form labels without enumerating product-line words.
_LABEL_RE = re.compile(
    r'(?u)(?<![^\W\d_])[^\W\d_][\w /()\-]{0,30}\s*[:：]\s*'
)

_PHRASES = [
    (re.compile(r'\bturn(?:ing|ed)? on\b'), ' power on '),
    (re.compile(r'\bturn(?:ing|ed)? off\b'), ' power off '),
]


def normalize(text, strip_labels=True):
    text = unicodedata.normalize('NFKC', str(text))
    text = _DATE_RE.sub(' ', text)
    if strip_labels:
        for _ in range(4):
            new = _LABEL_RE.sub(' ', text)
            if new == text:
                break
            text = new
    text = translate(text)
    text = text.lower()
    text = text.replace('’', "'")
    text = re.sub(r"\bcan't\b", ' cannot ', text)
    text = re.sub(r"\bwon't\b", ' will not ', text)
    text = re.sub(r"\b(\w+)n't\b", r'\1 not ', text)
    text = re.sub(r"'s\b", ' ', text)
    for pat, rep in _PHRASES:
        text = pat.sub(rep, text)
    return text


def _tokens_norm(norm):
    out = []
    for run in _CJK_RUN_RE.findall(norm):
        if len(run) == 1:
            out.append('cjk:' + run)
        for n in (2, 3):
            for i in range(len(run) - n + 1):
                out.append('cjk:' + run[i:i + n])
    for w in _WORD_RE.findall(norm):
        if _CJK_CHAR_RE.search(w):
            continue
        if w in STOP:
            continue
        if w.isascii() and _MODEL.fullmatch(w):
            continue
        if w.isascii():
            w = stem(w)
        out.append(w)
    return out


def tokens(text, strip_labels=True):
    return _tokens_norm(normalize(text, strip_labels))


def bigrams(seq):
    return {frozenset((seq[i], seq[i + 1])) for i in range(len(seq) - 1)
            if seq[i] != seq[i + 1]}


_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]

    rows = []
    df = {}
    for sid, row in sources.items():
        try:
            pns = [x.strip() for x in str(row.get('PN', '')).split(';')]
            if pn not in pns:
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            qv = row.get('Questions', '')
            if isinstance(qv, (list, tuple, set)):
                qtext = ' '.join(str(x) for x in qv)
            else:
                qtext = str(qv or '')

            t = set(tokens(title, strip_labels=False))
            q = set(tokens(qtext, strip_labels=False))
            c = set(tokens(content[:4000], strip_labels=False))

            qsets = []
            for part in re.split(r'[\n\r;；?？!！]+', qtext):
                part = part.strip()
                if part:
                    ps = set(tokens(part, strip_labels=False))
                    if ps:
                        qsets.append(ps)
            if not qsets and q:
                qsets = [q]

            rows.append((sid, t, q, c, qsets))
            for w in t | q | c:
                df[w] = df.get(w, 0) + 1
        except Exception:
            continue

    n = len(rows) or 1
    idf = {w: math.log(1.0 + n / (1.0 + d)) for w, d in df.items()}
    result = (rows, idf, n)

    if len(_cache) > 16:
        _cache.clear()
    _cache[key] = result
    return result


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []

        rows, idf, n = _index(pn, sources)
        if not rows:
            return []

        norm = normalize(str(text), strip_labels=True)
        qseq = _tokens_norm(norm)
        qset = set(qseq)
        if not qset:
            return []

        qknown = {w for w in qset if w in idf}
        if not qknown:
            return []

        codes = set(re.findall(
            r'(?<![A-Za-z0-9])(\d{4,5})(?![A-Za-z0-9])', norm
        ))

        maxidf = max(idf[w] for w in qknown)
        if maxidf < 0.45 and not codes:
            return []

        total = sum(idf[w] for w in qknown)
        if total < 0.7 and not codes:
            return []

        scored = []
        for sid, t, q, c, qsets in rows:
            tm = qknown & t
            qm = qknown & q
            cm = qknown & c
            if not tm and not qm and len(cm) < 2:
                continue

            base = 0.0
            for w in qknown:
                iw = idf[w]
                if w in t:
                    base += iw
                elif w in q:
                    base += 0.8 * iw
                elif w in c:
                    base += 0.18 * iw

            bestq = 0.0
            for qs in qsets:
                s = sum(idf[w] for w in (qknown & qs))
                if s > bestq:
                    bestq = s
            base += 0.35 * bestq

            codehit = False
            if codes:
                ct = sum(idf.get(x, maxidf) for x in codes if x in t)
                cq = sum(idf.get(x, maxidf) for x in codes if x in q)
                cc = sum(idf.get(x, maxidf) for x in codes if x in c)
                if ct:
                    base += 2.0 * ct
                    codehit = True
                elif cq:
                    base += 0.8 * cq
                    codehit = True
                elif cc:
                    base += 0.3 * cc

            scored.append((base, sid, len(tm), len(qm), len(cm), codehit, bestq))

        if not scored:
            return []

        scored.sort(key=lambda x: (-x[0], -x[6], -x[2], -x[3], x[1]))
        best = scored[0]
        denom = total + 0.5

        if best[0] / denom < 0.12 and not best[5]:
            return []
        if best[2] == 0 and best[3] == 0 and best[4] < 2 and not best[5]:
            return []

        floor = max(0.10 * denom, 0.55 * best[0])
        return [rec[1] for rec in scored[:limit] if rec[0] >= floor]
    except Exception:
        return []
