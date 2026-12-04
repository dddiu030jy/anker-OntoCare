"""Knowledge retrieval: find the entries for one product that answer a customer question."""

import re
import math
from collections import Counter


STOP = set("""
a an the and or but if then than so to of in at by for from with without into over under about as
is are was were be been being am i you he she it we they me my your his her its our their them us
this that these those what which who whom whose when where why how do does did done doing
can could should would will shall may might must
just very really any some all both each few more most other such only own same too also even still again ever never
please thanks thank hello hi dear
""".split())

LOW_WEIGHT = set("""
error errors fault faults warning warnings issue issues problem problems code codes type types product name
""".split())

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
    'disconnect': 'connect', 'connection': 'connect', 'connections': 'connect',
    'disconnection': 'connect', 'disconnections': 'connect', 'anomaly': 'abnormal',
    'anomalies': 'abnormal', 'abnormality': 'abnormal', 'abnormalities': 'abnormal',
    'insur': 'insurance', 'insurance': 'insurance', 'cabinet': 'cabinet', 'furniture': 'cabinet',
    'dark': 'night', 'nighttime': 'night', 'blur': 'blurry', 'rug': 'carpet', 'carpets': 'carpet',
    'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last', 'upgrad': 'update',
    'upgrade': 'update', 'delet': 'deleted', 'deleted': 'deleted', 'bump': 'collide',
    'collid': 'collide', 'collide': 'collide', 'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge',
    'overcharge': 'overcharge', 'rhythm': 'rhythm', 'exception': 'abnormal', 'hotter': 'burn',
    'died': 'stop', 'dead': 'stop', 'broken': 'broke', 'cracked': 'broke', 'crack': 'broke',
    'holder': 'tank', 'drains': 'drain', 'offline': 'offline',
    'odor': 'smell', 'odors': 'smell', 'odour': 'smell', 'odours': 'smell',
    'dry': 'dry', 'dried': 'dry', 'dries': 'dry', 'drying': 'dry',
}

_MODEL = re.compile(r'(?:[a-z]{1,2}\d{1,5}[a-z0-9]*|\d{4,5})')
_ERR_NEAR = re.compile(r'error|code|warning|alert|fault|fehlercode|probleemcode|problem\s+code|故障|错误', re.I)


def _collapse(s):
    return re.sub(r'(.)\1+', r'\1', s)


def stem(w):
    if len(w) <= 3:
        return SYN.get(w, w)

    if w.endswith('ies') and len(w) > 4:
        w = w[:-3] + 'y'
    elif w.endswith('ied') and len(w) > 4:
        w = w[:-3] + 'y'
    elif w.endswith('es') and len(w) > 4:
        w = w[:-2]
    elif w.endswith('s') and not w.endswith('ss') and len(w) > 3:
        w = w[:-1]

    if len(w) > 5 and w.endswith('ing'):
        w = w[:-3]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 4 and w.endswith('ed'):
        w = w[:-2]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]

    if len(w) > 3 and w.endswith('e'):
        w = w[:-1]

    return SYN.get(w, w)


def translate(text):
    text = str(text)
    for zh in _TKEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


def seq(text):
    text = translate(text).lower()
    out = []
    for t in re.findall(r'[a-z0-9]+', text):
        if _MODEL.fullmatch(t):
            continue
        if t in STOP:
            continue
        s = stem(t)
        if not s or s in STOP:
            continue
        out.append(s)
    return out


def with_compounds(tokens):
    out = list(tokens)
    for a, b in zip(tokens, tokens[1:]):
        if a != b:
            c = a + b
            if len(c) >= 6 and not _MODEL.fullmatch(c):
                out.append(c)
    return out


def bigrams(tokens):
    return {(tokens[i], tokens[i + 1]) for i in range(len(tokens) - 1) if tokens[i] != tokens[i + 1]}


def _extract_codes(text):
    codes = set()
    for m in re.finditer(r'(?<!\d)(\d{4})(?!\d)', text):
        c = m.group(1)
        if 1900 <= int(c) <= 2100:
            pre = text[max(0, m.start() - 40):m.start()]
            if not _ERR_NEAR.search(pre):
                continue
        codes.add(c)
    return codes


_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]

    rows = []
    for sid, row in sources.items():
        try:
            parts = [p.strip() for p in str(row.get('PN', '')).split(';')]
            if pn not in parts:
                continue

            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            qraw = row.get('Questions', '')
            if isinstance(qraw, (list, tuple, set)):
                questions = ' '.join(str(x) for x in qraw)
            else:
                questions = str(qraw or '')

            tseq = seq(title)
            qseq = seq(questions)
            cseq = seq(content[:5000])

            ttf = Counter(with_compounds(tseq))
            qtf = Counter(with_compounds(qseq))
            ctf = Counter(with_compounds(cseq))

            rows.append({
                'id': sid,
                't_tf': ttf,
                'q_tf': qtf,
                'c_tf': ctf,
                't_set': set(ttf),
                'q_set': set(qtf),
                'c_set': set(ctf),
                't_bg': bigrams(tseq),
                'q_bg': bigrams(qseq),
                'c_bg': bigrams(cseq),
                't_len': sum(ttf.values()),
                'q_len': sum(qtf.values()),
                'c_len': sum(ctf.values()),
                'title_text': title.lower(),
                'question_text': questions.lower(),
                'content_text': content.lower(),
            })
        except Exception:
            continue

    if not rows:
        result = ([], {}, (1.0, 1.0, 1.0))
        _cache[key] = result
        return result

    df = Counter()
    for r in rows:
        for term in set(r['t_set']) | set(r['q_set']) | set(r['c_set']):
            df[term] += 1

    n = len(rows)
    idf = {
        term: math.log(1 + (n - d + 0.5) / (d + 0.5))
        for term, d in df.items()
    }

    avg_t = sum(r['t_len'] for r in rows) / n or 1.0
    avg_q = sum(r['q_len'] for r in rows) / n or 1.0
    avg_c = sum(r['c_len'] for r in rows) / n or 1.0

    result = (rows, idf, (avg_t, avg_q, avg_c))
    if len(_cache) > 16:
        _cache.clear()
    _cache[key] = result
    return result


def _query_terms(text, idf):
    qseq = seq(text)
    q_terms = {}

    for t in with_compounds(qseq):
        if t in idf:
            w = 0.2 if t in LOW_WEIGHT else 1.0
            q_terms[t] = max(q_terms.get(t, 0.0), w)

    # General suffix fallback for compound words in other languages, e.g. basisstation -> station.
    for t in set(qseq):
        if t in idf or len(t) < 7:
            continue
        found = []
        for L in range(min(len(t) - 1, 12), 4, -1):
            suf = t[-L:]
            csuf = _collapse(suf)
            for dt in idf:
                if len(dt) >= 4 and _collapse(dt) == csuf:
                    found.append(dt)
            if found:
                break
        for dt in found[:2]:
            if dt not in q_terms:
                q_terms[dt] = 0.35

    return qseq, q_terms


def _bm25(q_terms, tf, dlen, avg_len, idf, binary=False):
    if not dlen or not q_terms:
        return 0.0
    score = 0.0
    k1 = 1.2
    b = 0.75
    for term, qw in q_terms.items():
        f = tf.get(term, 0)
        if not f:
            continue
        if binary:
            f = 1.0
        idfv = idf.get(term, 0.0)
        denom = f + k1 * (1.0 - b + b * dlen / avg_len)
        score += qw * idfv * f * (k1 + 1.0) / denom
    return score


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources:
            return []
        try:
            limit = int(limit)
        except Exception:
            limit = 3
        if limit <= 0:
            return []

        text = str(text)
        if not text.strip():
            return []

        rows, idf, avgs = _index(pn, sources)
        if not rows:
            return []

        codes = _extract_codes(text)
        strong_code = set()
        weak_code = set()
        if codes:
            for r in rows:
                if any(c in r['title_text'] or c in r['question_text'] for c in codes):
                    strong_code.add(r['id'])
                elif any(c in r['content_text'] for c in codes):
                    weak_code.add(r['id'])

        qseq, q_terms = _query_terms(text, idf)

        if not q_terms and not strong_code:
            return []

        if strong_code:
            cand = [r for r in rows if r['id'] in strong_code]
        else:
            cand = rows

        if not cand:
            return []

        if not q_terms:
            return [r['id'] for r in cand[:limit]]

        avg_t, avg_q, avg_c = avgs
        qbg = bigrams(qseq)
        total_q_idf = sum(idf.get(t, 0.0) * w for t, w in q_terms.items()) or 1.0

        scored = []
        for r in cand:
            is_strong_code = bool(codes and r['id'] in strong_code)

            mt = {t for t in q_terms if t in r['t_set']}
            mq = {t for t in q_terms if t in r['q_set']}
            mc = {t for t in q_terms if t in r['c_set']}

            title_q = mt | mq
            allm = title_q | mc

            if not allm and not is_strong_code:
                continue

            if allm:
                informative = [
                    t for t in title_q
                    if q_terms.get(t, 1.0) >= 0.5 and idf.get(t, 0.0) >= 0.8
                ]
                if not informative:
                    if len(title_q) < 2:
                        continue
                    if sum(idf.get(t, 0.0) * q_terms.get(t, 1.0) for t in title_q) < 1.2:
                        continue

                if not title_q:
                    if len(allm) < 2 or sum(idf.get(t, 0.0) for t in allm) < 1.5:
                        continue

                if len(allm) == 1:
                    only = next(iter(allm))
                    if idf.get(only, 0.0) < 1.0:
                        continue
                    if only not in title_q and idf.get(only, 0.0) < 1.8:
                        continue

            s_t = _bm25(q_terms, r['t_tf'], r['t_len'], avg_t, idf, binary=True)
            s_q = _bm25(q_terms, r['q_tf'], r['q_len'], avg_q, idf, binary=True)
            s_c = _bm25(q_terms, r['c_tf'], r['c_len'], avg_c, idf, binary=False)

            score = 2.2 * s_t + 2.8 * s_q + 0.9 * s_c

            if codes and r['id'] in weak_code:
                score += 2.0
            if is_strong_code:
                score += 20.0

            phrase = (
                len(qbg & r['t_bg'])
                + len(qbg & r['q_bg'])
                + 0.4 * len(qbg & r['c_bg'])
            )
            if phrase:
                score *= 1.0 + 0.12 * min(4.0, phrase)

            if allm:
                matched_idf = sum(idf.get(t, 0.0) * q_terms.get(t, 1.0) for t in allm)
                coverage = matched_idf / total_q_idf
                max_idf = max(idf.get(t, 0.0) for t in allm)
            else:
                coverage = 1.0
                max_idf = 1.0

            scored.append((score, r['id'], len(allm), coverage, len(title_q), max_idf))

        if not scored:
            return []

        scored.sort(key=lambda x: (-x[0], -x[2], -x[4]))

        best = scored[0]

        if best[0] < 0.9 and not strong_code:
            return []
        if best[5] < 0.8 and best[2] < 2 and not strong_code:
            return []
        if best[3] < 0.08 and best[4] < 2 and not strong_code:
            return []

        cut = max(0.9, 0.62 * best[0])

        out = []
        for s, sid, _cnt, _cov, _tq, _mx in scored:
            if s < cut:
                break
            out.append(sid)
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []
