"""Knowledge retrieval: find the entries for one product that answer a customer question."""

import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens doesn t don doesn do did has have had which who
whom solocam camera e25 e28 c20 s340 t2352 t2353 t2280 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many long act acts acting hold dont know mean means exactly actually
won isn isn aren wasn weren didn doesn haven hasn hadn couldn wouldn shouldn mustn shan ain'''.split())

_MODEL = re.compile(r'[te]\d{4}[a-z0-9]*|s\d{3}')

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
    # expanded domain vocabulary
    '机器人': 'robot', '扫地机器人': 'robot vacuum', '扫拖机器人': 'robot vacuum',
    '拖完': 'mopping', '拖': 'mop', '积水': 'excessive water puddle',
    '地面': 'floor', '地上': 'floor', '分享': 'share', '家里人': 'family', '家人': 'family',
    '尘袋': 'dust bag', '尘盒': 'dustbin', '集尘': 'dust',
    '重启': 'restart', '硬件': 'hardware', '机器': 'machine', '提示': 'prompt',
    '错误': 'error', '显示': 'show', '出现': 'appear', '一直': 'continuously',
    '还是': 'still', '报': 'report',
    # English phrase normalisation
    'turn on': 'power on', 'turns on': 'power on', 'turned on': 'power on',
    'turn off': 'power off', 'turns off': 'power off', 'turned off': 'power off',
    'switch on': 'power on', 'switch off': 'power off',
    'set up': 'setup', 'plug in': 'plug', 'log in': 'login', 'sign in': 'login',
    'wi-fi': 'wifi', 'wi fi': 'wifi', 'home hub': 'base station',
}
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {
    'charg': 'charg', 'charge': 'charg', 'charging': 'charg',
    'drain': 'drain', 'fail': 'fail', 'stuck': 'trapped', 'trap': 'trapped',
    'communicat': 'communication', 'qr': 'qr', 'abnormal': 'abnormal', 'dirty': 'dirty',
    'streak': 'streaks', 'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa',
    'power': 'power', 'weak': 'weak', 'warm': 'heat', 'warming': 'heat', 'heat': 'heat',
    'dock': 'station', 'grimy': 'dirty', 'dirt': 'dirty', 'filthy': 'dirty',
    'anomaly': 'abnormal', 'abnormality': 'abnormal', 'insur': 'insurance',
    'insurance': 'insurance', 'cabinet': 'cabinet', 'furniture': 'cabinet',
    'dark': 'night', 'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet',
    'carpets': 'carpet', 'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop',
    'lasts': 'last', 'upgrad': 'update', 'upgrade': 'update', 'delet': 'deleted',
    'deleted': 'deleted', 'bump': 'collide', 'collid': 'collide', 'collide': 'collide',
    'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge', 'overcharge': 'overcharge',
    'rhythm': 'rhythm', 'exception': 'abnormal', 'hotter': 'burn', 'died': 'stop',
    'dead': 'stop', 'broken': 'broke', 'cracked': 'broke', 'crack': 'broke',
    'holder': 'tank', 'drains': 'drain', 'offline': 'offline',
    'connection': 'connect', 'connections': 'connect', 'reconnection': 'reconnect',
    'disappear': 'deleted', 'disappears': 'deleted', 'disappearing': 'deleted',
    'vanish': 'deleted', 'vanishes': 'deleted', 'vanishing': 'deleted',
    'output': 'flow', 'outputs': 'flow', 'homebase': 'base', 'hub': 'base',
    'flash': 'flash', 'flashes': 'flash', 'flashing': 'flash',
    'recognize': 'recogniz', 'recognise': 'recogniz', 'recognis': 'recogniz',
    'recogniz': 'recogniz',
}


def stem(w):
    for _ in range(2):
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
        else:
            break
    if len(w) > 3 and w.endswith('e'):
        w = w[:-1]
    return SYN.get(w, w)


_DOMAIN_RAW = {
    'camera': ['camera', 'cameras', 'cam', 'solocam', 'doorbell', 'lens', 'footage', 'surveillance',
               'recording', 'recordings', 'record', 'video', 'videos', 'stream', 'streaming', 'live',
               '4k', 'resolution', 'privacy', 'motion', 'detection', 'spotlight', 'siren'],
    'vacuum': ['vacuum', 'vacuums', 'robot', 'robots', 'robovac', 'omni', 'sweeper', 'sweepers',
               'mop', 'mops', 'mopping', 'carpet', 'carpets', 'rug', 'rugs', 'dust', 'dustbag',
               'dustbin', 'lidar', 'map', 'maps', 'mapping', 'floor', 'floors', 'streak', 'streaks',
               'puddle', 'puddles', 'brush', 'brushes', 'tank', 'tanks', 'dock', 'docking', 'wash',
               'washing', 'sweep', 'sweeping', 'solution', 'solutions'],
    'pump': ['pump', 'pumps', 'pumping', 'breast', 'milk', 'nipple', 'nipples', 'flange', 'flanges',
             'lactation', 'wearable', 'letdown', 'breastfeed', 'breastfeeding'],
}
_DOMAIN_TERMS = {d: {stem(w) for w in ws} for d, ws in _DOMAIN_RAW.items()}


def translate(text):
    for zh in _TKEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


def seq(text):
    text = translate(str(text).lower())
    toks = re.findall(r'[a-z0-9]+', text)
    out = []
    for t in toks:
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


def _parse_questions(q):
    if not q:
        return []
    if isinstance(q, (list, tuple)):
        return [str(x) for x in q if str(x).strip()]
    parts = re.split(r'[\n;|]+', str(q))
    return [p.strip() for p in parts if p.strip()]


def _quick_tokens(text):
    out = set()
    for t in re.findall(r'[a-z0-9]+', str(text).lower()):
        if _MODEL.fullmatch(t) or t in STOP:
            continue
        out.add(stem(t))
    return out


_cache = {}
_gcache = {}


def _global_df(sources):
    key = (id(sources), len(sources))
    got = _gcache.get(key)
    if got is not None:
        return got
    df = {}
    n = 0
    for sid, row in sources.items():
        try:
            toks = set()
            title = str(row.get('Title', '') or '')
            toks |= set(seq(title))
            for qtext in _parse_questions(row.get('Questions', '')):
                toks |= set(seq(qtext))
            content = str(row.get('Content', '') or '')[:400]
            toks |= _quick_tokens(content)
            for w in toks:
                df[w] = df.get(w, 0) + 1
            n += 1
        except Exception:
            continue
    n = max(n, 1)
    idf = {w: math.log(1 + n / d) for w, d in df.items()}
    max_idf = math.log(1 + n)
    if len(_gcache) > 3:
        _gcache.clear()
    _gcache[key] = (idf, max_idf, n)
    return _gcache[key]


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    got = _cache.get(key)
    if got is not None:
        return got

    rows = []
    for sid, row in sources.items():
        try:
            pns = [p.strip() for p in str(row.get('PN', '')).split(';')]
            if pn not in pns:
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            qs = _parse_questions(row.get('Questions', ''))

            ts = seq(title)
            tset = set(ts)
            tb = bigrams(ts)

            qset = set()
            qb = set()
            for qtext in qs:
                qseq = seq(qtext)
                qset.update(qseq)
                qb |= bigrams(qseq)

            cset = set(seq(content[:2000]))

            traw = set(re.findall(r'[a-z0-9]+', title.lower()))
            qraw = set(re.findall(r'[a-z0-9]+', ' '.join(qs).lower()))
            rows.append((sid, tset, qset, cset, tb, qb, traw, qraw, title.lower()))
        except Exception:
            continue

    n = len(rows)
    if not n:
        out = (rows, {}, 1.0, None, 0)
        if len(_cache) > 8:
            _cache.clear()
        _cache[key] = out
        return out

    idf, max_idf, _gn = _global_df(sources)

    dom_counts = {d: 0 for d in _DOMAIN_TERMS}
    for r in rows:
        tq = r[1] | r[2]
        for d, lex in _DOMAIN_TERMS.items():
            if tq & lex:
                dom_counts[d] += 1

    prod_domain = None
    if dom_counts:
        bd = max(dom_counts, key=dom_counts.get)
        if dom_counts[bd] >= max(2, 0.25 * n):
            prod_domain = bd

    out = (rows, idf, max_idf, prod_domain, n)
    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = out
    return out


def _query_domains(qset):
    counts = {}
    for d, lex in _DOMAIN_TERMS.items():
        c = len(qset & lex)
        if c:
            counts[d] = c
    if not counts:
        return set()
    mx = max(counts.values())
    return {d for d, c in counts.items() if c == mx}


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []

        raw_text = str(text)
        rows, idf, max_idf, prod_domain, _n = _index(pn, sources)
        if not rows:
            return []

        low = translate(raw_text.lower())
        qseq = seq(raw_text)
        qset = set(qseq)
        if not qset:
            return []

        qb = bigrams(qseq)
        qraw = set(re.findall(r'[a-z0-9]+', low))
        qraw_spec = {w for w in qraw if len(w) >= 4 and w not in STOP and not _MODEL.fullmatch(w)}
        qraw_idf = {w: idf.get(stem(w), max_idf) for w in qraw_spec}
        qraw_denom = sum(qraw_idf.values()) or 1.0

        # --- error-code lookup -------------------------------------------------
        codes = re.findall(
            r'(?:错误码|故障码|error(?:\s*code)?|alert|warning|fehlercode|probleemcode|problem\s*code)'
            r'\s*[:：]?\s*([A-Z]?\d{2,4})(?![A-Za-z0-9])',
            raw_text, re.I)
        errctx = bool(re.search(
            r'(错误|故障|报错|报警|提示|error|code|warning|alert|fault|problem|报)',
            raw_text, re.I))
        bare = []
        if errctx:
            bare = re.findall(r'(?<![A-Za-z0-9])([A-Z]{1,2}\d{1,4}|\d{4})(?![A-Za-z0-9])', raw_text)
            bare = [b for b in bare if not re.fullmatch(r'[TS]\d{3,4}', b, re.I)]

        code_terms = codes if codes else bare
        code_rows = set()
        if code_terms:
            for r in rows:
                title_l = r[8]
                if any(re.search(r'(?<![A-Z0-9])' + re.escape(b) + r'(?![A-Z0-9])',
                                 title_l, re.I) for b in code_terms):
                    code_rows.add(r[0])
            if not code_rows:
                return []

        # --- device-domain veto ------------------------------------------------
        qd = _query_domains(qset)
        if prod_domain and qd and prod_domain not in qd:
            return []

        # --- scoring -----------------------------------------------------------
        q = set(qset)
        total = sum(idf.get(w, max_idf) for w in q) or 1.0
        qsize = len(q)
        pn_lower = str(pn).lower()

        scored = []
        for r in rows:
            sid, T, Q, C, TB, QB, traw, row_qraw, title_lower = r
            if code_rows and sid not in code_rows:
                continue

            tm = q & T
            qm = (q & Q) - tm
            cm = q & C
            if not tm and not qm and not cm:
                continue

            matched = 0.0
            n_any = 0
            for w in q:
                iw = idf.get(w, max_idf)
                wt = 0.0
                if w in T:
                    wt = 1.0
                elif w in Q:
                    wt = 0.92
                if w in C and wt < 0.40:
                    wt = 0.40
                if wt:
                    matched += iw * wt
                    n_any += 1

            cov = matched / total
            n_tq = len(tm) + len(qm)

            if tm:
                t_match = sum(idf.get(w, max_idf) for w in tm)
                t_unmatched = sum(idf.get(w, max_idf) for w in (T - q))
                prec = t_match / (t_match + 0.35 * t_unmatched + 1e-9)
            else:
                prec = 0.0

            score = cov * (0.65 + 0.35 * prec)

            if qb and TB:
                score *= 1 + 0.12 * min(3, len(qb & TB))
            if qb and QB:
                score *= 1 + 0.08 * min(3, len(qb & QB))

            if qraw_spec:
                inter_t = sum(qraw_idf[w] for w in (qraw_spec & traw))
                inter_q = sum(qraw_idf[w] for w in (qraw_spec & row_qraw))
                if inter_t:
                    score *= 1 + 0.20 * (inter_t / qraw_denom)
                if inter_q:
                    score *= 1 + 0.08 * (inter_q / qraw_denom)

            if pn_lower and pn_lower in title_lower:
                score *= 1.08
            if code_rows and sid in code_rows:
                score *= 1.30

            scored.append((score, sid, cov, n_tq, n_any))

        if not scored:
            return []

        scored.sort(key=lambda x: -x[0])
        best_score, _best_sid, best_cov, best_ntq, best_nany = scored[0]

        if qsize <= 2:
            ok = (best_ntq >= 1 and best_cov >= 0.30) or (best_nany >= 2 and best_cov >= 0.45)
        elif qsize <= 4:
            ok = (best_cov >= 0.42 or
                  (best_ntq >= 2 and best_cov >= 0.25) or
                  (best_ntq >= 1 and best_nany >= 3 and best_cov >= 0.30))
        else:
            ok = (best_cov >= 0.48 or
                  (best_ntq >= 2 and best_cov >= 0.26) or
                  (best_ntq >= 1 and best_nany >= 4 and best_cov >= 0.34))
        if not ok:
            return []

        out = []
        for score, sid, cov, _ntq, _nany in scored:
            if score < best_score * 0.55 or cov < best_cov * 0.55:
                break
            out.append(sid)
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []
