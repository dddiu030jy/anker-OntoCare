"""Knowledge retrieval: find the entries for one product that answer a customer question.

Ticket text is first stripped of form-style labels ("Product Name:", "Problem
Code:", ...), then entries are scored with a field-weighted BM25 over Title,
Questions and Content.  Stated fault codes act as hard constraints.
"""
import re
import math
from collections import Counter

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
       'anomalies': 'abnormal', 'anomal': 'abnormal', 'anomaly': 'abnormal',
       'abnormality': 'abnormal', 'exception': 'abnormal', 'insur': 'insurance', 'insurance': 'insurance',
       'cabinet': 'cabinet', 'furniture': 'cabinet', 'dark': 'night', 'nighttime': 'night', 'blur': 'blurry',
       'rug': 'carpet', 'carpets': 'carpet', 'battery': 'battery', 'mopp': 'mop', 'mopping': 'mop', 'lasts': 'last',
       'upgrad': 'update', 'upgrade': 'update', 'delet': 'deleted', 'deleted': 'deleted', 'bump': 'collide',
       'collid': 'collide', 'collide': 'collide', 'burn': 'burn', 'hot': 'burn', 'overcharg': 'overcharge',
       'overcharge': 'overcharge', 'rhythm': 'rhythm', 'hotter': 'burn', 'died': 'stop', 'dead': 'stop',
       'broken': 'broke', 'cracked': 'broke', 'crack': 'broke', 'holder': 'tank', 'drains': 'drain',
       'offline': 'offline'}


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


# device / part codes such as T2351, S340, X10, E28, 7031 -- carry no lexical meaning
_MODEL = re.compile(r'^(?=[a-z0-9]*\d)[a-z]{0,3}\d{2,}[a-z0-9]*$')

# a form-field label: at most four words immediately followed by a colon
_LABEL = re.compile(
    r'(?:^|(?<=[\s.;,>|/]))'
    r'([A-Za-z\u00C0-\u024F\u4E00-\u9FFF][^:：\n]{0,40})[:：]\s*'
)


def _strip_labels(text):
    def repl(m):
        label = m.group(1)
        if '?' in label or len(label.split()) > 4:
            return m.group(0)
        return ' '
    return _LABEL.sub(repl, text)


_CODE_KW = re.compile(
    r'(?:error|err|code|alert|warning|warn|tip|fault|fehlercode|probleemcode|foutcode|'
    r'\u6545\u969c\u7801|\u9519\u8bef\u7801|\u6545\u969c)'
    r'\s*(?:code|nr\.?|no\.?)?\s*[:：=#]?\s*(\d{3,5})(?!\d)', re.I)
_BARE_CODE = re.compile(r'(?<![A-Za-z0-9])(\d{4})(?![0-9A-Za-z])')


def _codes(text):
    hard = set(_CODE_KW.findall(text))
    soft = set(_BARE_CODE.findall(text)) - hard
    soft = {c for c in soft if not (len(c) == 4 and c[:2] in ('19', '20'))}
    return hard, soft


def seq(text):
    toks = re.findall(r'[a-z0-9]+', translate(text).lower())
    out = []
    for t in toks:
        if _MODEL.match(t) or t in STOP:
            continue
        out.append(stem(t))
    return out


_cache = {}

K1 = 1.5
B = 0.3


def _index(pn, sources):
    key = (pn, id(sources), len(sources))
    got = _cache.get(key)
    if got is not None:
        return got
    rows = []
    for sid, row in sources.items():
        try:
            pns = str(row.get('PN', '') or '')
            if pn not in [p.strip() for p in pns.split(';')]:
                continue
            title = str(row.get('Title', '') or '')
            content = str(row.get('Content', '') or '')
            qs = row.get('Questions', '') or ''
            if isinstance(qs, (list, tuple)):
                qs = ' '.join(str(x) for x in qs)
            tcnt = Counter(seq(title))
            qcnt = Counter(seq(str(qs)))
            ccnt = Counter(seq(_strip_labels(content)[:2500]))
            tnums = set(re.findall(r'\d{3,5}', title))
            cnums = set(re.findall(r'\d{3,5}', content))
            rows.append((sid, tcnt, qcnt, ccnt, tnums, cnums))
        except Exception:
            continue
    n = len(rows)
    df = {}
    for r in rows:
        for w in set(r[1]) | set(r[2]) | set(r[3]):
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1.0 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}
    total_len = 0.0
    for r in rows:
        total_len += (3.0 * sum(r[1].values()) + 2.5 * sum(r[2].values())
                      + 1.0 * sum(r[3].values()))
    avgdl = (total_len / n) if n else 1.0
    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = (rows, idf, df, n, avgdl)
    return _cache[key]


def retrieve(pn, text, sources, limit=3):
    try:
        if not pn or not text or not sources:
            return []
        raw = str(text)
        if not raw.strip():
            return []
        rows, idf, df, n, avgdl = _index(pn, sources)
        if not rows:
            return []

        # ---- fault / error codes are hard constraints -------------------
        hard, soft = _codes(raw)
        keep = None
        if hard or soft:
            tcodes = set()
            acodes = set()
            for r in rows:
                tcodes |= r[4]
                acodes |= r[5]
            if hard:
                if hard & tcodes:
                    use, in_title = hard & tcodes, True
                elif hard & acodes:
                    use, in_title = hard & acodes, False
                else:
                    return []          # a stated error code nothing mentions
            else:
                use = soft & tcodes
                in_title = True
            if use:
                keep = set()
                for r in rows:
                    if in_title:
                        if r[4] & use:
                            keep.add(r[0])
                    elif (r[4] | r[5]) & use:
                        keep.add(r[0])

        # ---- lexical query ----------------------------------------------
        qset = []
        seen = set()
        for t in seq(_strip_labels(raw)):
            if t in idf and t not in seen:
                seen.add(t)
                qset.append(t)

        if not qset:
            if keep:
                return [r[0] for r in rows if r[0] in keep][:limit]
            return []
        total = sum(idf[t] for t in qset)

        scored = []
        for r in rows:
            sid = r[0]
            if keep is not None and sid not in keep:
                continue
            tcnt, qcnt, ccnt = r[1], r[2], r[3]
            dl = (3.0 * sum(tcnt.values()) + 2.5 * sum(qcnt.values())
                  + 1.0 * sum(ccnt.values()))
            norm = K1 * (1.0 - B + B * ((dl / avgdl) if avgdl else 1.0))
            s = 0.0
            midf = 0.0
            mc = 0
            for t in qset:
                w = (3.0 * min(tcnt.get(t, 0), 2)
                     + 2.5 * min(qcnt.get(t, 0), 2)
                     + min(ccnt.get(t, 0), 4))
                if not w:
                    continue
                it = idf[t]
                mc += 1
                midf += it
                s += it * (w * (K1 + 1.0)) / (w + norm)
            if not mc:
                continue
            scored.append((s, midf, mc, sid))

        if not scored:
            if keep:
                return [r[0] for r in rows if r[0] in keep][:limit]
            return []

        scored.sort(key=lambda x: (-x[0], -x[1]))

        if keep is not None:                 # code evidence is decisive
            return [x[3] for x in scored[:limit]]

        best = scored[0]
        coverage = best[1] / total if total else 0.0
        if coverage < 0.17:
            return []
        out = []
        for s, midf, mc, sid in scored:
            if len(out) >= limit:
                break
            if s >= 0.55 * best[0] and midf >= 0.12 * total:
                out.append(sid)
        return out
    except Exception:
        return []
