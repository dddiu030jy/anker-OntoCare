"""Knowledge retrieval: find the entries for one product that answer a customer question.

Only entries whose PN field lists the requested product are ever returned, best first.
An empty list is returned when nothing in the product really fits the question.
"""

import re
import math

STOP = set('''what should i do if my the a an is are it to for of on with and or this eufy pro anker please
how does can s1 t2080 t8d04 when why not me you we be been am was were will would could there that these those in at by from as
but so just very really any some get got keep keeps still even also only then than them they its our your too one two all up out about
way wrong normal something thing issue problem work works working happen happens doesn t don doesn do did has have had which who
whom e25 e28 c20 s340 t2352 t2353 t2280 t8170 t2071 want need seems seem like using use used try after before again
anymore never always stops stop much many act acts acting hold dont know mean means exactly actually'''.split())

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


def _bigrams(toks):
    out = set()
    for i in range(len(toks) - 1):
        a, b = toks[i], toks[i + 1]
        if a != b:
            out.add(frozenset((a, b)))
    return frozenset(out)


def _txt(v):
    if v is None:
        return ''
    if isinstance(v, (list, tuple)):
        return ' '.join(str(x) for x in v)
    return str(v)


_GC = {}
_PC = {}


def _build(sources):
    key = (id(sources), len(sources))
    got = _GC.get(key)
    if got is not None:
        return got
    entries = {}
    allpn = set()
    for sid, row in sources.items():
        try:
            pns = [p.strip().lower() for p in _txt(row.get('PN', '')).split(';') if p.strip()]
            title = _txt(row.get('Title', ''))
            qs = _txt(row.get('Questions', ''))
            content = _txt(row.get('Content', ''))
        except Exception:
            continue
        tseq = seq(title)
        tt = frozenset(tseq)
        qt = frozenset(seq(qs)) if qs else frozenset()
        ct = frozenset(seq(content[:1400]))
        entries[sid] = (pns, tt, qt, ct, _bigrams(tseq), title.lower())
        allpn.update(pns)
    df = {}
    for sid in entries:
        pns, tt, qt, ct, tb, tl = entries[sid]
        for w in tt | qt | ct:
            df[w] = df.get(w, 0) + 1
    n = max(1, len(entries))
    gidf = dict((w, math.log(1.0 + n / d)) for w, d in df.items())
    gi = (entries, allpn, gidf, n)
    if len(_GC) > 3:
        _GC.clear()
        _PC.clear()
    _GC[key] = gi
    return gi


def _product(pn, sources):
    key = (id(sources), len(sources), str(pn))
    got = _PC.get(key)
    if got is not None:
        return got
    entries, allpn, gidf, n = _build(sources)
    pnl = str(pn).strip().lower()
    if not pnl:
        return None
    ids = [sid for sid in entries if pnl in entries[sid][0]]
    if not ids:
        ids = [sid for sid in entries if any(pnl in p for p in entries[sid][0])]
    keep = set(ids)
    rows = []
    others = []
    for sid in entries:
        pns, tt, qt, ct, tb, tl = entries[sid]
        dl = len(tt) + 0.9 * len(qt) + 0.3 * min(len(ct), 60)
        if sid in keep:
            rows.append((sid, tt, qt, ct, dl, tb, pnl in tl))
        else:
            others.append((sid, tt, qt, ct, dl, None, False))
    m = len(rows)
    if not m:
        res = (rows, others, frozenset(), 1.0, pnl, gidf, allpn)
        _PC[key] = res
        return res
    cnt = {}
    for sid, tt, qt, ct, dl, tb, pnt in rows:
        for w in tt:
            if len(w) >= 3 and not any(ch.isdigit() for ch in w):
                cnt[w] = cnt.get(w, 0) + 1
    need = max(2, int(0.28 * m) + 1)
    anchors = frozenset(w for w, c in cnt.items() if c >= need)
    avgdl = sum(r[4] for r in rows) / float(m) or 1.0
    res = (rows, others, anchors, avgdl, pnl, gidf, allpn)
    _PC[key] = res
    return res


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources:
            return []
        text = str(text)
        if not text.strip():
            return []
        prod = _product(pn, sources)
        if not prod:
            return []
        rows, others, anchors, avgdl, pnl, gidf, allpn = prod
        if not rows:
            return []
        qseq = seq(text)
        qset = frozenset(qseq)
        if not qset:
            return []
        wts = {}
        for w in qset:
            wts[w] = gidf.get(w, 1.0)
        qb = _bigrams(qseq)

        def base_score(tt, qt, ct, dl):
            s = 0.0
            tm = qset & tt
            if tm:
                s += sum(wts[w] for w in tm)
            qm = qset & qt
            if qm:
                s += 0.85 * sum(wts[w] for w in qm)
            cm = (qset & ct) - tt - qt
            if cm:
                s += 0.45 * sum(wts[w] for w in cm)
            if s <= 0.0:
                return 0.0
            ln = 1.0 / (0.62 + 0.38 * (dl / avgdl))
            if ln > 1.55:
                ln = 1.55
            elif ln < 0.55:
                ln = 0.55
            return s * ln

        # explicit error codes / model codes in the query
        codes = set(re.findall(r'(?<![A-Za-z0-9])([A-Za-z]{0,3}\d{2,4}[A-Za-z]{0,2})(?![A-Za-z0-9])', text))
        codes |= set(re.findall(r'(?<![A-Za-z0-9])([A-Za-z]{1,3}\d[A-Za-z]{1,3})(?![A-Za-z0-9])', text))
        codes = set(c.lower() for c in codes
                    if len(c) >= 3 and c.lower() not in allpn and not _MODEL.fullmatch(c.lower()))

        if codes:
            keep = [r for r in rows if codes & (r[1] | r[2] | r[3])]
            if keep:
                rows = keep
            else:
                seen = False
                for r in others:
                    if codes & (r[1] | r[2] | r[3]):
                        seen = True
                        break
                hard = [c for c in codes
                        if c.isdigit() or re.fullmatch(r'[a-z]{1,3}\d{2,4}', c)]
                if seen or hard:
                    return []

        scored = []
        for sid, tt, qt, ct, dl, tb, pnt in rows:
            s = base_score(tt, qt, ct, dl)
            if s <= 0.0:
                continue
            if qb and tb:
                ov = len(qb & tb)
                if ov:
                    s *= 1.0 + 0.05 * min(3, ov)
            if pnt:
                s *= 1.06
            scored.append((s, sid))
        if not scored:
            return []
        scored.sort(key=lambda x: (-x[0], x[1]))
        top = scored[0][0]
        if top < 2.0:
            return []

        if not (qset & anchors):
            # the question never mentions this product's own domain, so ask for
            # stronger evidence, and give up if another product fits much better
            if top < 3.0:
                return []
            ob = 0.0
            for sid, tt, qt, ct, dl, tb, pnt in others:
                s = base_score(tt, qt, ct, dl)
                if s > ob:
                    ob = s
            if ob > 2.0 and ob > 1.35 * top:
                return []

        floor = top * 0.55
        if floor < 2.0:
            floor = 2.0
        out = []
        for s, sid in scored:
            if s < floor:
                break
            out.append(sid)
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []
