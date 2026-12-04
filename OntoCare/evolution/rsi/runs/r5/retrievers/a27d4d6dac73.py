"""Knowledge retrieval: find the entries for one product that answer a customer question."""

import re
import math
from collections import Counter

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens doesn t don doesn do did has have had which who
whom solocam camera e25 e28 c20 s340 t2352 t2353 t2280 t8123 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many long act acts acting hold dont know mean means exactly actually app application'''.split())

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
 '通信': 'communication', '水箱': 'water tank', '不工作': 'stop working completely', '续': 'last',
 '多久': 'how long', '使用时间': 'last', '按键': 'button', '同时按': 'button', '无法': 'cannot', '失败': 'fails',
 '声音': 'audio noise', '清扫': 'cleaning', '打扫': 'cleaning', '扫地机': 'vacuum', '清洁': 'cleaning',
 '吸不干净': 'poor cleaning weak suction', '漏扫': 'poor cleaning', '地板': 'floor', '指示灯': 'indicator light',
 '喇叭口': 'flange', '接触点': 'contact point', '夜视': 'night vision', '夜间': 'night', '晚上': 'night',
 '画面': 'image', '保险': 'insurance', '柜子': 'cabinet', '只吸尘': 'vacuum only', '厚地毯': 'carpet',
 '离线': 'offline', '重新连': 'reconnect connect', '连不上': 'connect fail', '上网': 'wifi',
 '分辨': 'recognize', '识别': 'recognize', '一边': 'while', '电量': 'battery level', '异常': 'abnormal',
 '传感器': 'sensor', '保养': 'maintenance', '耗材': 'accessories', '清洁液': 'cleaning solution',
 '购买': 'buy purchase', '价格': 'price', '保修': 'warranty', '退货': 'return refund',
 '曲线': 'curve', '节奏': 'rhythm', '过充': 'overcharge battery protection', '保护': 'protection',
 '烫': 'burn hot', '皮肤': 'skin', '断电': 'power off', '断开': 'disconnect', '删除': 'deleted', '删掉': 'deleted',
 '开机': 'power on', '关机': 'power off', '闪': 'flashing', '红色': 'red', '日志': 'log', '升级': 'update upgrade',
 '洗拖布': 'mop washing', '报错': 'error', '故障': 'error fault', '撞': 'collide bump', '障碍': 'obstacles',
 '出水': 'water', '水泵': 'water pump', '安装': 'install', '耗电': 'battery power', '功能': 'feature',
 '怎么用': 'how use', '怎么开': 'how turn on', '开启': 'turn on', '关闭': 'turn off', '卡顿': 'lag',
 '不亮': 'not light', '没反应': 'no response', '不动': 'not moving', '过热': 'overheat', '发烫': 'hot burn',
 '吵': 'noise loud', '嗡嗡': 'noise', '缺水': 'insufficient water', '顽固': 'stubborn', '污渍': 'stains',
 '出奶': 'milk output', '吸不出': 'no suction milk', '往下掉': 'drain dropping', '掉电': 'drain',
 '太阳能板': 'solar panel', '完全': 'completely', '突然': 'suddenly', '次数': 'sessions',
 '坏了': 'broken', '破裂': 'broke', '裂': 'broke',
}
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {
    'charg': 'charg', 'charge': 'charg', 'drain': 'drain', 'fail': 'fail', 'stuck': 'trapped',
    'trap': 'trapped', 'communicat': 'communication', 'qr': 'qr', 'abnormal': 'abnormal',
    'dirty': 'dirty', 'streak': 'streaks', 'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa',
    'power': 'power', 'weak': 'weak', 'warm': 'heat', 'warming': 'heat', 'heat': 'heat',
    'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty', 'filthy': 'dirty', 'reconnect': 'connect',
    'disconnect': 'connect', 'anomaly': 'abnormal', 'abnormality': 'abnormal', 'insur': 'insurance',
    'insurance': 'insurance', 'cabinet': 'cabinet', 'furniture': 'cabinet', 'dark': 'night',
    'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet', 'carpets': 'carpet', 'battery': 'battery',
    'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last', 'upgrad': 'update', 'upgrade': 'update',
    'delet': 'deleted', 'deleted': 'deleted', 'bump': 'collide', 'collid': 'collide',
    'collide': 'collide', 'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge',
    'overcharge': 'overcharge', 'rhythm': 'rhythm', 'exception': 'abnormal', 'hotter': 'burn',
    'died': 'stop', 'dead': 'stop', 'broken': 'broke', 'cracked': 'broke', 'crack': 'broke',
    'holder': 'tank', 'drains': 'drain', 'offline': 'offline', 'dri': 'dry',
    'cleaner': 'clean',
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


_MODEL = re.compile(r'(?:[a-z]{1,2}\d{2,}[a-z0-9]*|[a-z]\d[a-z]\d{2,})')
_CAMEL = re.compile(r'(?<=[a-z])(?=[A-Z])')
_TOKEN = re.compile(r'[a-z0-9]+')


def seq(text):
    text = translate(str(text))
    text = _CAMEL.sub(' ', text)
    out = []
    for t in _TOKEN.findall(text.lower()):
        if _MODEL.fullmatch(t):
            continue
        if t in STOP:
            continue
        out.append(stem(t))
    return out


def terms(text):
    return set(seq(text))


def bigrams(s):
    return {frozenset((s[i], s[i + 1])) for i in range(len(s) - 1) if s[i] != s[i + 1]}


_QSPLIT = re.compile(r'[\n\r;|]+')


def _question_parts(val):
    if isinstance(val, (list, tuple)):
        parts = [str(x) for x in val]
    else:
        parts = _QSPLIT.split(str(val or ''))
    return [p.strip() for p in parts if p and p.strip()]


_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    cached = _cache.get(key)
    if cached is not None:
        return cached

    rows = []
    df = Counter()
    for sid, row in sources.items():
        try:
            pnfield = str(row.get('PN', '') or '')
            parts = [p.strip() for p in pnfield.split(';')]
            if pn not in parts:
                continue

            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            qparts = _question_parts(row.get('Questions', ''))
            qtext = ' '.join(qparts)

            tt = seq(title)
            qt = []
            qbg = set()
            for part in qparts:
                ps = seq(part)
                qt.extend(ps)
                qbg |= bigrams(ps)

            ct = seq(content)
            tcnt = Counter(tt)
            qcnt = Counter(qt)
            ccnt = Counter(ct)

            rows.append({
                'sid': sid,
                'title': tcnt,
                'questions': qcnt,
                'content': ccnt,
                'title_bg': bigrams(tt),
                'q_bg': qbg,
                'title_lower': title.lower(),
                'q_lower': qtext.lower(),
                'content_lower': content.lower(),
            })

            for w in set(tt) | set(qt) | set(ct):
                df[w] += 1
        except Exception:
            continue

    n = len(rows) or 1
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    _cache[key] = (rows, idf, n)
    return _cache[key]


def _has_code(text, code):
    return re.search(r'(?<!\d)' + re.escape(code) + r'(?!\d)', text) is not None


def _score_rows(rows, qseq, qb, idf, n, allow_single=False):
    qset = {w for w in qseq if w in idf}
    if not qset:
        return []

    total = sum(idf[w] for w in qset) or 1e-9
    scored = []

    for r in rows:
        t = r['title']
        qc = r['questions']
        cc = r['content']

        tm = [w for w in qset if t.get(w)]
        qm = [w for w in qset if qc.get(w)]
        cm = [w for w in qset if cc.get(w)]

        matched_set = set(tm) | set(qm) | set(cm)

        if not allow_single:
            strong = len(tm) + len(qm)
            if strong == 0 and len(cm) < 2:
                continue
            if len(matched_set) == 1:
                w = next(iter(matched_set))
                if idf.get(w, 0) < 2.2:
                    continue

        if not matched_set:
            continue

        tw = sum(idf[w] for w in tm)
        qw = sum(idf[w] for w in qm)
        cw = sum(idf[w] for w in cm)
        cov = sum(idf[w] for w in matched_set) / total

        base = 2.4 * tw + 2.0 * qw + 0.45 * cw
        score = (base / total) * (0.65 + 0.45 * cov)

        if qb:
            bgo = len(qb & (r['title_bg'] | r['q_bg'])) / len(qb)
            score *= 1.0 + 0.45 * bgo

        scored.append((score, r['sid']))

    scored.sort(key=lambda x: -x[0])
    return scored


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []

        text = str(text)
        rows, idf, n = _index(pn, sources)
        if not rows:
            return []

        qseq = seq(text)
        qb = bigrams(qseq)

        all_nums = set(re.findall(r'(?<!\d)(\d{4})(?!\d)', text))
        ctx_nums = set(re.findall(
            r'(?i)(?:error(?:\s*code)?|warning|fehler(?:code)?|erreur|erro|probleemcode|foutcode|problem\s*code|code|故障码|错误码|报错)\s*[:：]?\s*(\d{4})(?!\d)',
            text
        ))

        code_rows = []
        explicit_missing = False

        for num in all_nums:
            tq_hits = [
                r for r in rows
                if _has_code(r['title_lower'], num) or _has_code(r['q_lower'], num)
            ]
            if tq_hits:
                code_rows.extend(tq_hits)
            elif num in ctx_nums:
                c_hits = [r for r in rows if _has_code(r['content_lower'], num)]
                if c_hits:
                    code_rows.extend(c_hits)
                else:
                    explicit_missing = True

        if code_rows:
            uniq = {}
            for r in code_rows:
                uniq[r['sid']] = r
            code_rows = list(uniq.values())
            scored = _score_rows(code_rows, qseq, qb, idf, n, allow_single=True)
            if scored:
                return [sid for _, sid in scored[:limit]]
            return [r['sid'] for r in code_rows[:limit]]

        if explicit_missing:
            return []

        scored = _score_rows(rows, qseq, qb, idf, n)
        if not scored:
            return []

        best = scored[0][0]
        if best < 0.30:
            return []

        floor = max(0.30, 0.60 * best)
        return [sid for s, sid in scored[:limit] if s >= floor]
    except Exception:
        return []
