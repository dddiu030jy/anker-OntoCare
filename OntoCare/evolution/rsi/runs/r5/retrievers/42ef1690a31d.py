"""Knowledge retrieval: find the entries for one product that answer a customer question."""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens don t don doesn do did has have had which who
whom solocam camera e25 e28 c20 s340 t2352 t2353 t2280 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many long act acts acting hold dont know mean means exactly actually'''.split())

# Generic support-form / ticket-template labels, not product vocabulary.
STOP.update('''product products name names description descriptions type types code codes source sources
order orders date dates message messages receipt receipts upload uploads image images'''.split())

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
    'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty', 'filthy': 'dirty',
    'reconnect': 'connect', 'disconnect': 'connect', 'anomaly': 'abnormal', 'abnormality': 'abnormal',
    'insur': 'insurance', 'insurance': 'insurance', 'cabinet': 'cabinet', 'furniture': 'cabinet',
    'dark': 'night', 'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet', 'carpets': 'carpet',
    'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last', 'upgrad': 'update',
    'upgrade': 'update', 'delet': 'deleted', 'deleted': 'deleted', 'bump': 'collide',
    'collid': 'collide', 'collide': 'collide', 'burn': 'burn', 'hot': 'burn',
    'overcharg': 'overcharge', 'overcharge': 'overcharge', 'rhythm': 'rhythm',
    'exception': 'abnormal', 'hotter': 'burn', 'died': 'stop', 'dead': 'stop',
    'broken': 'broke', 'cracked': 'broke', 'crack': 'broke', 'holder': 'tank',
    'drains': 'drain', 'offline': 'offline', 'connection': 'connect', 'connectivity': 'connect',
}


def stem(w):
    if len(w) > 4 and w.endswith('ied'):
        w = w[:-3] + 'y'
    elif len(w) > 4 and w.endswith('ies'):
        w = w[:-3] + 'y'
    elif len(w) > 5 and w.endswith('ing'):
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


_MODEL = re.compile(r'[te]\d{4}[a-z0-9]*|s\d{3}')


def seq(text):
    text = translate(text)
    toks = re.findall(r'[a-z0-9]+', text.lower())
    out = []
    for t in toks:
        if _MODEL.fullmatch(t):
            continue
        if t in STOP:
            continue
        out.append(stem(t))
    return out


def bigrams(s):
    return {frozenset((s[i], s[i + 1])) for i in range(len(s) - 1) if s[i] != s[i + 1]}


def _questions_list(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(v) for v in value if str(v).strip()]
    if isinstance(value, dict):
        return [str(v) for v in value.values() if str(v).strip()]
    s = str(value).strip()
    if not s:
        return []
    parts = re.split(r'[\n\r]+|\s*[;|]\s*|(?<=\?)\s+|(?<=？)\s+', s)
    return [p.strip(" \t\"'[]") for p in parts if p.strip(" \t\"'[]")]


_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]

    rows = []
    for sid, row in sources.items():
        try:
            pn_field = str(row.get('PN', '') or '')
            if pn not in pn_field:
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')[:3500]
            qtexts = _questions_list(row.get('Questions'))

            tseq = seq(title)
            cseq = seq(content)
            ts = frozenset(tseq)
            cs = frozenset(cseq)
            tbg = bigrams(tseq)
            cbg = bigrams(cseq)

            qds = []
            qbs = []
            for qt in qtexts:
                qs = seq(qt)
                if qs:
                    qds.append(frozenset(qs))
                    qbs.append(bigrams(qs))

            raw = title + ' ' + content + ' ' + ' '.join(qtexts)
            codes = set(re.findall(r'(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9])', raw))

            rows.append((sid, ts, tbg, qds, qbs, cs, cbg, codes))
        except Exception:
            continue

    n = len(rows) or 1
    df = {}
    for _sid, ts, _tbg, qds, _qbs, cs, _cbg, _codes in rows:
        docs = [ts, cs] + qds
        for terms in docs:
            for w in terms:
                df[w] = df.get(w, 0) + 1

    idf = {w: math.log(1.0 + n / d) for w, d in df.items()}
    if len(_cache) > 24:
        _cache.clear()
    _cache[key] = (rows, idf)
    return _cache[key]


def _field_score(q, qb, total, idf, fterms, fbig):
    m = q & fterms
    if not m:
        return 0.0, 0, 0.0
    msum = sum(idf.get(w, 0.0) for w in m)
    extra = sum(idf.get(w, 0.0) for w in fterms - q)
    cov = msum / total
    prec = msum / (msum + 0.06 * extra + 1e-9)
    big = len(qb & fbig) / len(qb) if qb else 0.0
    score = cov * (0.55 + 0.45 * prec) * (1.0 + 0.30 * big)
    return score, len(m), msum


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []
        pn = str(pn).strip()
        text = str(text)

        rows, idf = _index(pn, sources)
        if not rows:
            return []

        qseq = seq(text)
        query = set(qseq)
        qb = bigrams(qseq)
        q = {w for w in query if w in idf}

        code_context = bool(re.search(
            r'(?:错误码|故障码|error(?:\s*code)?|alert|warning|fehlercode|probleemcode|problem\s*code|\bcode\b)',
            text, re.I))
        raw_codes = re.findall(r'(?<![A-Za-z0-9])(\d{4})(?![A-Za-z0-9])', text)
        codes = [c for c in raw_codes if not (c.startswith('19') or c.startswith('20'))]
        codes = list(dict.fromkeys(codes))
        code_set = set(codes)

        hit_indices = set()
        code_counts = {}
        if code_set:
            for i, row in enumerate(rows):
                mc = code_set & row[7]
                if mc:
                    hit_indices.add(i)
                    code_counts[i] = len(mc)

        if hit_indices:
            candidate_rows = [row for i, row in enumerate(rows) if i in hit_indices]
        elif code_set and code_context:
            return []
        else:
            candidate_rows = rows

        if not q:
            if hit_indices:
                ordered = sorted(hit_indices, key=lambda i: (-code_counts[i], i))
                return [rows[i][0] for i in ordered[:limit]]
            return []

        total = sum(idf[w] for w in q) or 1e-9
        has_code_hits = bool(hit_indices)
        scored = []

        for row in candidate_rows:
            sid, ts, tbg, qds, qbs, cs, cbg, row_codes = row

            t_sc, t_m, t_ms = _field_score(q, qb, total, idf, ts, tbg)
            q_sc = 0.0
            q_m = 0
            q_ms = 0.0
            for fterms, fbig in zip(qds, qbs):
                sc, m, ms = _field_score(q, qb, total, idf, fterms, fbig)
                if sc > q_sc:
                    q_sc, q_m, q_ms = sc, m, ms
            c_sc, c_m, c_ms = _field_score(q, qb, total, idf, cs, cbg)

            base = t_sc + 1.25 * q_sc + 0.45 * c_sc
            if base <= 0.0:
                continue
            base += 0.10 * min(t_sc, q_sc)

            if code_set:
                mc = len(code_set & row_codes)
                if mc:
                    base += 4.0 + 0.8 * mc

            terms_m = max(t_m, q_m, c_m)
            matched_idf = max(t_ms, q_ms, c_ms)
            scored.append((base, sid, terms_m, matched_idf))

        if not scored:
            return []

        scored.sort(key=lambda x: (-x[0], x[1]))
        best = scored[0][0]

        if not has_code_hits:
            if best < 0.26:
                return []
            if scored[0][2] < 2 and scored[0][3] < 0.90 and best < 0.85:
                return []
        else:
            if best < 0.05:
                return []

        if has_code_hits:
            floor = max(0.10, 0.55 * best)
        else:
            floor = max(0.24, 0.60 * best)

        out = []
        for score, sid, _terms, _midf in scored:
            if score < floor:
                break
            out.append(sid)
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []
