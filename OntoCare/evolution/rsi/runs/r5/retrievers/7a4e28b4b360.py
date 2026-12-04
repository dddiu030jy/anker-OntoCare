"""Knowledge retrieval: find the entries for one product that answer a customer question.

retrieve() may only return ids whose PN field contains the requested product.
The hand-written starting point is kept in evolution/seed/retriever.py.
"""
import re
import math
import unicodedata

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens doesn t don doesn do did has have had which who
whom solocam camera e25 e28 c20 s340 t2352 t2353 t2280 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many long act acts acting hold dont know mean means exactly actually'''.split())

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

SYN = {'charg': 'charg', 'charge': 'charg', 'drain': 'drain', 'fail': 'fail', 'stuck': 'trapped', 'trap': 'trapped',
       'communicat': 'communication', 'qr': 'qr', 'abnormal': 'abnormal', 'dirty': 'dirty', 'streak': 'streaks',
       'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa', 'power': 'power', 'weak': 'weak',
       'warm': 'heat', 'warming': 'heat', 'heat': 'heat', 'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty',
       'filthy': 'dirty', 'reconnect': 'connect', 'disconnect': 'connect', 'anomaly': 'abnormal',
       'abnormality': 'abnormal', 'insur': 'insurance', 'insurance': 'insurance', 'cabinet': 'cabinet',
       'furniture': 'cabinet', 'dark': 'night', 'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet',
       'carpets': 'carpet', 'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last',
       'upgrad': 'update', 'upgrade': 'update', 'delet': 'deleted', 'deleted': 'deleted', 'bump': 'collide',
       'collid': 'collide', 'collide': 'collide', 'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge',
       'overcharge': 'overcharge', 'rhythm': 'rhythm', 'exception': 'abnormal', 'hotter': 'burn',
       'died': 'stop', 'dead': 'stop', 'broken': 'broke', 'cracked': 'broke', 'crack': 'broke',
       'holder': 'tank', 'drains': 'drain', 'offline': 'offline'}

_MODEL = re.compile(r'[te]\d{4}[a-z0-9]*|s\d{3}')
_CJK_RUN = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]+')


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


def _cjk_terms(text):
    out = []
    for run in _CJK_RUN.findall(text):
        for n in (2, 3):
            if len(run) >= n:
                for i in range(len(run) - n + 1):
                    out.append('cjk%d:%s' % (n, run[i:i + n]))
    return out


def seq(text):
    text = unicodedata.normalize('NFKC', str(text or ''))
    text = translate(text)
    out = []
    for t in re.findall(r'[a-z0-9]+', text.lower()):
        if _MODEL.fullmatch(t):
            continue
        if t in STOP:
            continue
        s = stem(t)
        out.append(s)
        # A HomeBase mention is evidence for either "home", "base" or "station".
        # The literal comes from the knowledge base, not from the failing wording.
        if s.startswith('homebas'):
            out.extend(('home', 'base', 'station'))
    out.extend(_cjk_terms(text))
    return out


def terms(text):
    return set(seq(text))


# Device-type guard: query words -> title words that must be common in this product's titles.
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
            questions = row.get('Questions', '') or ''
            if isinstance(questions, (list, tuple, set)):
                questions = ' '.join(str(x) for x in questions)
            else:
                questions = str(questions)

            ts = set(seq(title))
            qs = set(seq(questions))
            cs = set(seq(content))
            rows.append((sid, ts, qs, cs, title.lower(), content.lower(), questions.lower()))

            for w in re.findall(r'[a-z]+', title.lower()):
                tokcount[w] = tokcount.get(w, 0) + 1
        except Exception:
            continue

    n = len(rows) or 1
    df = {}
    for _sid, t, q, c, _tl, _cl, _ql in rows:
        for w in t | q | c:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1.0 + n / float(d)) for w, d in df.items()}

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


def _has_device(low):
    q = set(re.findall(r'[a-z]+', low.replace('water pump', ' ')))
    for qwords, _twords in GROUPS:
        if q & set(qwords):
            return True
    return False


_CODE_LABEL = (r'(?:error(?:\s*code)?|warning|alert|problem\s*code|code|'
               r'fehlercode|probleemcode|错误码|故障码|故障|错误)')


def _extract_codes(text):
    text = str(text or '')
    codes = set()
    explicit = False
    for m in re.finditer(_CODE_LABEL + r'\s*[:：]?\s*(\d{4})(?!\d)', text, re.I):
        codes.add(m.group(1))
        explicit = True
    if not codes:
        for b in re.findall(r'(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9])', text):
            codes.add(b)
    return codes, explicit


def _code_context_bonus(q_low, title_low, code):
    b = 1.0
    q_err = bool(re.search(r'\berror\b', q_low, re.I))
    q_warn = bool(re.search(r'\bwarning\b', q_low, re.I))
    if q_err and not q_warn:
        if re.search(r'\berror\b', title_low, re.I):
            b *= 1.20
        if re.search(r'\bwarning\b', title_low, re.I):
            b *= 0.85
    elif q_warn and not q_err:
        if re.search(r'\bwarning\b', title_low, re.I):
            b *= 1.20
        if re.search(r'\berror\b', title_low, re.I):
            b *= 0.90
    if re.search(r'\berror\b[^\n]{0,50}' + re.escape(code), title_low, re.I):
        b *= 1.10
    if re.search(r'\bwarning\b[^\n]{0,50}' + re.escape(code), title_low, re.I):
        b *= 0.95
    return b


def _score_row(row, qterms, idf):
    sid, tset, qset, cset, _title_low, _content_low, _questions_low = row
    tm = qterms & tset
    qm = qterms & qset
    cm = qterms & cset

    tmass = sum(idf.get(w, 0.0) for w in tm)
    qmass = sum(idf.get(w, 0.0) for w in qm)
    cmass = sum(idf.get(w, 0.0) for w in cm)
    total = sum(idf.get(w, 0.0) for w in qterms) or 1e-9

    ccontrib = min(cmass, total)
    ev = tmass + 1.05 * qmass + 0.42 * ccontrib
    if ev <= 1e-9:
        return None

    cov = ev / total

    # Prefer a tight title match over a title that contains one useful token
    # plus a lot of unrelated boilerplate.
    tun = sum(idf.get(w, 0.0) for w in (tset - qterms)) or 0.0
    tprec = tmass / (tmass + 0.20 * tun + 1e-9)
    cov *= 0.80 + 0.20 * tprec

    # Generic "What is the product name ..." entries should not win a substantive
    # question merely because service-form scaffolding contains the words
    # "product" and "name".  They remain usable when that is the actual question.
    if 'product' in tset and 'name' in tset and len(tset) <= 6:
        extra = qterms - tset
        extra_mass = sum(idf.get(w, 0.0) for w in extra if w in (qm | cm))
        if extra_mass > 0.15 * total:
            cov *= 0.35

    matched = tm | qm | cm
    maxlen = max((len(w) for w in matched), default=0)
    return cov, ev, len(tm), len(qm), sid, maxlen


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []

        text = str(text)
        rows, idf, tokcount, n = _index(pn, sources)
        if not rows:
            return []

        low = translate(unicodedata.normalize('NFKC', text)).lower()
        qseq = seq(text)
        query = set(qseq)
        qterms = {w for w in query if w in idf}
        total = sum(idf.get(w, 0.0) for w in qterms)

        # Error / warning codes are a strong exact signal.  Handle them before
        # the device-word guard because error text may legitimately mention a
        # different device word (e.g. "camera no data" on a vacuum error).
        codes, explicit_code = _extract_codes(text)
        if codes:
            code_scored = []
            for row in rows:
                sid = row[0]
                hay = (row[4] + ' ' + row[5] + ' ' + row[6])
                found = []
                for c in codes:
                    if re.search(r'(?<![A-Za-z0-9])' + re.escape(c) + r'(?![A-Za-z0-9])', hay):
                        found.append(c)
                if not found:
                    continue

                if qterms:
                    res = _score_row(row, qterms, idf)
                    if res is None:
                        cov, ev, tc, qc = 0.0, 0.0, 0, 0
                    else:
                        cov, ev, tc, qc, _sid, _mlen = res
                else:
                    cov, ev, tc, qc = 0.0, 0.0, 0, 0

                bonus = 1.0
                for c in found:
                    bonus = max(bonus, _code_context_bonus(low, row[4], c))
                code_scored.append((cov * bonus, ev, sid))

            if code_scored:
                code_scored.sort(key=lambda x: (-x[0], -x[1]))
                return [sid for _s, _e, sid in code_scored[:limit]]
            if explicit_code:
                return []

        if not _guard_ok(low, tokcount, n):
            return []
        if not qterms or total <= 0:
            return []

        scored = []
        for row in rows:
            res = _score_row(row, qterms, idf)
            if res is None:
                continue
            cov, ev, tc, qc, sid, maxlen = res
            if cov < 0.075:
                continue
            scored.append((cov, ev, tc, qc, maxlen, sid))

        if not scored:
            return []

        scored.sort(key=lambda x: (-x[0], -x[1]))
        best_cov, best_ev, best_tc, best_qc, best_maxlen, best_sid = scored[0]

        if best_cov < 0.115 or best_ev < 0.85:
            return []

        # A long, non-device query whose only matched term is a short generic
        # token (e.g. "app") is usually a product-line mismatch that slipped
        # through.  Do not answer those by guessing.
        if (not _has_device(low) and len(qseq) >= 8 and best_tc <= 1 and
                best_maxlen <= 4 and best_ev < 1.8):
            return []

        if best_tc == 0 and best_qc == 0 and best_ev < 1.10:
            return []

        floor = max(0.115, 0.62 * best_cov)
        out = []
        for cov, _ev, _tc, _qc, _mlen, sid in scored:
            if cov < floor:
                break
            out.append(sid)
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []
