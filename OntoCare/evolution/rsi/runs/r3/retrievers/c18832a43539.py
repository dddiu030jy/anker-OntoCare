"""Knowledge retrieval: find entries for one product that answer a customer question.

The index is built once per product/source and scores title, customer-question
paraphrases, and content separately.  A product-line guard prevents a vacuum
question from being answered by a camera or pump entry (and vice versa).
"""
import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro omni robot vacuum breast pump anker please
how does can s1 t2080 t8d04 when why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens happened happening don t don doesn do did has have had which who
whom solocam camera e25 e28 c20 s340 t2352 t2353 t2280 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many long act acts acting hold dont know mean means exactly actually
nothing without around near beside inside outside whole entire currently now today yesterday recently basically
someone anyone everyone anything everything maybe perhaps approximately quite enough lot lots bit little
fix solve resolve check checking checked tried trying possible help advice
supports support using uses used works working'''.split())

TRANSLATIONS = {
    # broad device / feature vocabulary
    '摄像头': 'camera', '摄像机': 'camera', '监控': 'security camera', '门铃': 'doorbell',
    '机器人': 'robot vacuum', '扫地机': 'vacuum', '扫地机器人': 'robot vacuum',
    '吸尘器': 'vacuum', '便携清洗部件': 'portable cleaning pdc', '便携清洗': 'portable cleaning pdc',
    '清洗部件': 'portable cleaning', '便携': 'portable',
    '吸奶器': 'pump', '吸奶': 'pump', '母乳': 'breast milk', '奶': 'milk',
    '奶嘴': 'nipple', '喇叭口': 'flange', '乳头': 'nipple', '泌乳': 'lactation',
    '固件': 'firmware', '升级': 'update upgrade', '更新': 'update',
    '地图': 'map', '噪音': 'noise', '异响': 'noise', '怪声': 'abnormal noise',
    '漏水': 'water leak', '滤网': 'filter', '重置': 'reset', '恢复出厂': 'reset factory',
    '序列号': 'serial number', '不出水': 'no water', '烘干': 'dry drying',
    '续航': 'battery last', '使用时间': 'last', '能用多久': 'last', '用多久': 'last',
    '多长时间': 'last', '多久': 'last', '寿命': 'last', '电量': 'battery level',
    '充电座': 'charging dock base station', '充电': 'charging', '无法开机': 'cannot power on',
    '连接': 'connect', '连不上': 'connect fail', '连不回去': 'connect fail back',
    '断开': 'disconnect', '重新连': 'reconnect connect', '掉线': 'offline',
    '回充': 'return station', '错误码': 'error code', '报错': 'error fault',
    '报': 'report', '提示': 'prompt', '故障': 'error fault',
    '清洗': 'cleaning clean', '清洁': 'cleaning clean', '清洁液': 'cleaning solution',
    '消毒': 'sterilize', '自定义': 'custom', '吸乳节奏': 'pumping rhythm custom',
    '设置': 'set setting', '添加': 'adding add app', '二维码': 'qr code',
    '太阳能板': 'solar panel', '太阳能': 'solar', '电池': 'battery',
    '吸力': 'suction', '拖地': 'mopping mop', '拖布': 'mop', '水痕': 'streaks',
    '印子': 'marks stains', '条纹': 'streaks', '地毯': 'carpet', '厚地毯': 'carpet',
    '边刷': 'side brush', '滚刷': 'roller brush', '滚筒': 'roller',
    '加热': 'heating', '弹性': 'elastic', '语音助手': 'alexa google assistant smart home',
    '第三方': '3rd-party smart home', '通知': 'notifications', '推送': 'notifications',
    '熟人': 'familiar face', '存储卡': 'memory card', '内存卡': 'memory card',
    '墙边': 'walls corners', '墙角': 'walls corners', '角落': 'corners',
    '基站': 'base station', '集尘袋': 'dust bag', '卡住': 'trapped', '被困': 'trapped',
    '脏': 'dirty', '脏兮兮': 'dirty', '吸尘': 'vacuums', '差别': 'difference',
    '区别': 'difference', '全天': '24/7 continuous', '24小时': 'continuous',
    '一直': 'continuous', '连续录': 'continuous recording', '手机': 'app',
    '倒计时': 'countdown', '通信': 'communication', '通讯': 'communication',
    '水箱': 'water tank', '不工作': 'stop working completely', '续': 'last',
    '按键': 'button', '同时按': 'button', '无法': 'cannot', '失败': 'fails',
    '声音': 'audio noise', '清扫': 'cleaning', '打扫': 'cleaning',
    '清洁效果': 'cleaning effect', '吸不干净': 'poor cleaning weak suction',
    '漏扫': 'poor cleaning', '地板': 'floor', '地面': 'floor', '旁边': 'near around',
    '周围': 'around', '指示灯': 'indicator light', '灯': 'light',
    '接触点': 'contact point', '夜视': 'night vision', '夜间': 'night',
    '晚上': 'night', '画面': 'image', '保险': 'insurance', '柜子': 'cabinet',
    '只吸尘': 'vacuum only', '离线': 'offline', '上网': 'wifi',
    '分辨': 'recognize', '识别': 'recognize', '一边': 'while', '异常': 'abnormal anomaly',
    '传感器异常': 'sensor anomaly', '传感器': 'sensor',
    '保养': 'maintenance', '耗材': 'accessories', '购买': 'buy purchase',
    '价格': 'price', '保修': 'warranty', '退货': 'return refund',
    '曲线': 'curve', '节奏': 'rhythm', '过充': 'overcharge battery protection',
    '保护': 'protection', '烫': 'burn hot', '皮肤': 'skin', '断电': 'power off',
    '删除': 'deleted', '删掉': 'deleted', '开机': 'power on',
    '关机': 'power off', '闪': 'flashing', '一闪一闪': 'flashing',
    '红色': 'red', '日志': 'log', '洗拖布': 'mop washing',
    '撞': 'collide bump', '障碍物': 'obstacles', '障碍': 'obstacles',
    '什么都没有': 'no obstacles nothing', '没有障碍': 'no obstacles',
    '清除': 'clear', '清理': 'clear clean', '水泵': 'water pump',
    '安装': 'install', '耗电': 'battery power', '功能': 'feature',
    '怎么用': 'how use', '怎么开': 'how turn on', '开启': 'turn on',
    '关闭': 'turn off', '卡顿': 'lag', '不亮': 'not light',
    '没反应': 'no response', '没有反应': 'no response', '按': 'press',
    '按住': 'press hold', '不动': 'not moving', '过热': 'overheat',
    '发烫': 'hot burn', '吵': 'noise loud', '嗡嗡': 'noise',
    '缺水': 'insufficient water', '顽固': 'stubborn', '污渍': 'stains',
    '出奶': 'milk output', '吸不出': 'no suction milk', '往下掉': 'drain dropping',
    '掉电': 'drain', '完全': 'completely', '突然': 'suddenly',
    '次数': 'sessions', '坏了': 'broken', '破裂': 'broke', '裂': 'broke',
    '积水': 'excessive water', '很多水': 'excessive water', '水多': 'excessive water',
    '瓷砖': 'tile', '尤其': 'especially', '设置错': 'setting wrong',
    '发霉': 'musty mold', '臭味': 'odor smell', '异味': 'odor', '潮湿': 'damp',
    '自清洁': 'self cleaning', '脏水': 'dirty water', '污水': 'wastewater',
    '效果': 'effect', '差': 'poor', '洗': 'clean',
    '重启': 'restart', '硬件': 'hardware', '差不多': 'approximately',
    '不接': 'without',
}
_TKEYS = sorted(TRANSLATIONS, key=len, reverse=True)

SYN = {
    'charg': 'charg', 'charge': 'charg', 'charger': 'charg',
    'drain': 'drain', 'drains': 'drain', 'fail': 'fail', 'fails': 'fail',
    'stuck': 'trapped', 'trap': 'trapped', 'trapped': 'trapped',
    'communicat': 'communication', 'communication': 'communication',
    'connection': 'connect', 'connect': 'connect',
    'reconnect': 'reconnect', 'disconnect': 'reconnect', 'disconnected': 'reconnect',
    'qr': 'qr', 'abnormal': 'abnormal', 'anomaly': 'abnormal',
    'abnormality': 'abnormal', 'exception': 'abnormal',
    'dirty': 'dirty', 'grimy': 'dirty', 'dirt': 'dirty', 'filthy': 'dirty',
    'streak': 'streaks', 'streaks': 'streaks', 'stain': 'streaks',
    'mark': 'streaks', 'marks': 'streaks',
    'wall': 'wall', 'corner': 'corner', 'alexa': 'alexa',
    'power': 'power', 'weak': 'weak', 'warm': 'heat', 'warming': 'heat',
    'heat': 'heat', 'hot': 'burn', 'burn': 'burn', 'hotter': 'burn',
    'dock': 'station', 'station': 'station',
    'reconnect': 'reconnect', 'offline': 'offline',
    'insur': 'insurance', 'insurance': 'insurance',
    'cabinet': 'cabinet', 'furniture': 'cabinet', 'dark': 'night',
    'nighttime': 'night', 'blur': 'blurry', 'blurry': 'blurry',
    'rug': 'carpet', 'carpets': 'carpet', 'carpet': 'carpet',
    'battery': 'battery', 'batteries': 'battery', 'batt': 'battery',
    'mopp': 'mop', 'mopping': 'mop', 'mops': 'mop',
    'lasts': 'last', 'life': 'last', 'lifespan': 'last',
    'upgrad': 'update', 'upgrade': 'update', 'updat': 'update',
    'delet': 'deleted', 'delete': 'deleted', 'deleted': 'deleted',
    'deleting': 'deleted', 'disappear': 'deleted', 'disappearing': 'deleted',
    'vanish': 'deleted', 'gone': 'deleted', 'remov': 'deleted',
    'bump': 'collide', 'collid': 'collide', 'collide': 'collide',
    'overcharg': 'overcharge', 'overcharge': 'overcharge',
    'rhythm': 'rhythm', 'died': 'stop', 'dead': 'stop',
    'broken': 'broke', 'cracked': 'broke', 'crack': 'broke',
    'holder': 'tank', 'drains': 'drain',
    'odour': 'odor', 'odor': 'odor', 'smell': 'odor', 'smelly': 'odor',
    'stink': 'odor', 'musty': 'musty', 'damp': 'damp',
    'leak': 'leak', 'leaks': 'leak', 'leaking': 'leak',
}


def stem(w):
    if len(w) > 4 and w.endswith('ies'):
        w = w[:-3] + 'y'
    elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]

    if len(w) > 5 and w.endswith('ing'):
        w = w[:-3]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 4 and w.endswith('ed'):
        w = w[:-2]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'sl':
            w = w[:-1]
    elif len(w) > 3 and w.endswith('e'):
        w = w[:-1]
    return SYN.get(w, w)


STOP_STEMS = {stem(w) for w in STOP}


def translate(text):
    for zh in _TKEYS:
        if zh in text:
            text = text.replace(zh, ' ' + TRANSLATIONS[zh] + ' ')
    return text


def normalize(text):
    text = str(text)
    # “not connected to X” is a condition, not the requested feature.
    text = re.sub(r'不接[\u4e00-\u9fff]{1,8}', ' ', text)
    return translate(text)


_MODEL = re.compile(r'[ts]\d{1,4}[a-z0-9]*|e\d{4}[a-z0-9]*')
_CODE = re.compile(r'(?<![A-Za-z0-9])([0-9]{4}|[A-Z]{1,2}[0-9][0-9A-Z])(?![A-Za-z0-9])', re.I)
_ERROR_CONTEXT = re.compile(
    r'(错误码|故障码|error|alert|warning|code|shows?|报|提示|Fehlercode|Probleemcode|Problem Code)',
    re.I,
)


def seq(text):
    text = normalize(text)
    toks = re.findall(r'[a-z0-9]+', text.lower())
    out = []
    for t in toks:
        if _MODEL.fullmatch(t):
            continue
        if t in STOP:
            continue
        s = stem(t)
        if s in STOP_STEMS:
            continue
        if s == 'homebas':
            out.extend(['base', 'station'])
        out.append(s)
    return out


def bigrams(tokens):
    return {frozenset((tokens[i], tokens[i + 1])) for i in range(len(tokens) - 1)
            if tokens[i] != tokens[i + 1]}


def _cat_tokens(text):
    text = normalize(text).lower()
    return {stem(t) for t in re.findall(r'[a-z0-9]+', text)}


def _norm_terms(words):
    return {stem(w) for w in words.split()}


CATEGORY_TERMS = {
    'camera': _norm_terms(
        'camera cameras cam solocam doorbell security surveillance lens video footage '
        'recording recordings night vision motion detection'
    ),
    'vacuum': _norm_terms(
        'vacuum vacuums robovac robot robotic omni sweeper sweep mop mops mopping '
        'dust wastewater sewage roller carpet carpets tile tiles puddle puddles '
        'streak streaks dock pdc portable selfcleaning obstacle obstacles'
    ),
    'pump': _norm_terms(
        'pump pumps pumping breast milk nipple nipples flange lactation wearable suction letdown'
    ),
}

CATEGORY_PHRASES = {
    'camera': ('night vision', 'motion detection', 'continuous recording',
               'security camera', 'memory card', 'sd card'),
    'vacuum': ('sensor anomaly', 'sensor abnormal', 'wall sensor', 'dust bag',
               'dirty water', 'clean water', 'water tank', 'wastewater tank',
               'portable cleaning', 'deep cleaning', 'roller mop', 'mop washing',
               'self cleaning', 'self-cleaning', 'charging dock',
               'cleaning solution'),
    'pump': ('breast pump', 'milk output', 'pumping rhythm', 'nipple shield',
             'charging case'),
}


_cache = {}


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    if key in _cache:
        return _cache[key]

    rows = []
    for sid, row in sources.items():
        try:
            pns = str(row.get('PN', '')).split(';')
            if pn not in pns:
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')[:5000]
            questions = row.get('Questions', '') or ''
            if isinstance(questions, (list, tuple, set)):
                questions = ' '.join(str(x) for x in questions)
            else:
                questions = str(questions)
            questions = questions[:5000]

            tseq = seq(title)
            qseq = seq(questions)
            cseq = seq(content)

            tset = set(tseq)
            qset = set(qseq)
            cset = set(cseq)
            allset = tset | qset | cset

            norm_title = normalize(title).lower()
            traw = set(re.findall(r'[a-z0-9]+', norm_title))
            codes = {c.upper() for c in _CODE.findall(title + ' ' + content + ' ' + questions)}

            rows.append({
                'sid': sid,
                't': tset,
                'q': qset,
                'c': cset,
                'all': allset,
                'tbig': bigrams(tseq),
                'qbig': bigrams(qseq),
                'traw': traw,
                'cat': _cat_tokens(title),
                'codes': codes,
            })
        except Exception:
            continue

    n = len(rows) or 1
    df = {}
    for e in rows:
        for w in e['all']:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + n / d) for w, d in df.items()}

    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = (rows, idf, n)
    return _cache[key]


def _category_guard(low, rows, n):
    qtok = _cat_tokens(low)
    qscore = {}
    for cat, terms in CATEGORY_TERMS.items():
        s = len(qtok & terms)
        for ph in CATEGORY_PHRASES.get(cat, ()):
            if ph in low:
                s += 1.5
        qscore[cat] = s

    best_cat, best_score = max(qscore.items(), key=lambda kv: kv[1])
    if best_score < 1.0:
        return True

    support = {}
    for cat, terms in CATEGORY_TERMS.items():
        support[cat] = sum(1 for e in rows if e['cat'] & terms)

    pcat, ps = max(support.items(), key=lambda kv: kv[1])
    need = max(1, int(0.15 * n))
    if ps < need:
        return True
    if pcat == best_cat:
        return True

    # Mixed query: it explicitly mentions the product's own line, so allow it.
    if (qtok & CATEGORY_TERMS[pcat]) or any(ph in low for ph in CATEGORY_PHRASES.get(pcat, ())):
        return True

    # The product itself has meaningful support for the query's line.
    if support.get(best_cat, 0) >= need:
        return True

    return False


def _score_entry(e, qset, qraw, qbig, idf, qcodes):
    total = sum(idf.get(w, 0.0) for w in qset) or 1e-9

    tm = qset & e['t']
    qm = (qset & e['q']) - tm
    cm = (qset & e['c']) - tm - qm

    tsum = sum(idf.get(w, 0.0) for w in tm)
    qsum = sum(idf.get(w, 0.0) for w in qm)
    csum = sum(idf.get(w, 0.0) for w in cm)

    title_cov = tsum / total
    quest_cov = qsum / total
    content_cov = csum / total

    score = title_cov + 0.62 * quest_cov + 0.26 * content_cov

    both = (qset & e['t']) & (qset & e['q'])
    if both:
        score += 0.10 * sum(idf.get(w, 0.0) for w in both) / total

    tb = qbig & e['tbig']
    qb = qbig & e['qbig']
    if tb:
        score += min(0.18, 0.05 * len(tb))
    if qb:
        score += min(0.14, 0.035 * len(qb))

    if e['traw']:
        ov = len(qraw & e['traw']) / len(e['traw'])
        score *= 1 + 0.04 * ov

    if tsum:
        extra = sum(idf.get(w, 0.0) for w in e['t'] - qset)
        prec = tsum / (tsum + 0.10 * extra + 1e-9)
        score *= 0.90 + 0.10 * prec

    if qcodes and (e['codes'] & qcodes):
        score += 0.35

    return score, len(tm), len(qm), len(cm), title_cov


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources or not str(text).strip():
            return []
        text = str(text)

        rows, idf, n = _index(pn, sources)
        if not rows:
            return []

        low = normalize(text).lower()
        if not _category_guard(low, rows, n):
            return []

        qcodes = {c.upper() for c in _CODE.findall(text)}
        rows_iter = rows
        if qcodes and _ERROR_CONTEXT.search(text):
            rows_iter = [e for e in rows if e['codes'] & qcodes]
            if not rows_iter:
                return []

        qseq = seq(text)
        if not qseq:
            return []

        qset = {w for w in set(qseq) if w in idf}
        if not qset:
            return []

        qraw = set(re.findall(r'[a-z0-9]+', low))
        qbig = bigrams(qseq)

        scored = []
        for e in rows_iter:
            score, tcnt, qcnt, ccnt, tcov = _score_entry(e, qset, qraw, qbig, idf, qcodes)

            # Content-only matches need to be broad; otherwise prefer curated fields.
            if not (qset & e['t']) and not (qset & e['q']):
                csum = sum(idf.get(w, 0.0) for w in (qset & e['c']))
                total = sum(idf.get(w, 0.0) for w in qset) or 1e-9
                if csum < 0.55 * total or ccnt < 3:
                    continue

            scored.append((score, e['sid'], tcnt, qcnt, ccnt, tcov))

        if not scored:
            return []

        scored.sort(key=lambda x: -x[0])
        best = scored[0]
        best_score, best_sid, best_tcnt, best_qcnt, _best_ccnt, _best_tcov = best

        if best_score < 0.20:
            if not (best_score >= 0.16 and (best_tcnt >= 2 or (best_tcnt >= 1 and best_qcnt >= 2))):
                return []

        # Low-confidence results should not drag in unrelated alternatives.
        if best_score < 0.30 and (best_tcnt == 0 and best_qcnt < 2):
            return []
        if best_score < 0.30:
            return [best_sid]

        floor = max(0.20, 0.65 * best_score)
        out = [sid for s, sid, _tc, _qc, _cc, _cov in scored[:limit] if s >= floor]
        return out
    except Exception:
        return []
