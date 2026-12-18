"""카톡방용 카드 이미지 생성기.

  python3 tools/cards.py daily  data/raw.json 20261218 out.png
  python3 tools/cards.py weekly data/raw.json 20261221 20261225 out.png
"""
import sys, os, json, html as H
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import load, attach_prices  # noqa: E402

DAYS = '월화수목금토일'
SITE = 'suwonauction.github.io'


def eok(n):
    e, m = n // 100000000, round((n % 100000000) / 10000)
    return f"{e}억 {m:,}만" if e and m else (f"{e}억" if e else f"{m:,}만")


def wd(d):
    import datetime
    return DAYS[datetime.date(int(d[:4]), int(d[4:6]), int(d[6:])).weekday()]


CAUTION = ('유치권', '지분', '대지권', '인수', '철회', '법정지상권', '위반건축물')


def case_notes(raw_path):
    """사건번호 → 매각물건명세서 비고 + 비고란 (특수 권리 문구 확인용)."""
    try:
        return {r[0]: (r[7] or '') + ' ' + (r[12] or '' if isinstance(r[12], str) else '') for r in json.load(open(raw_path))}
    except Exception:
        return {}


def best_apt(groups, notes):
    """첫 줄에 올릴 '볼만한 아파트': 인수 위험·특수 권리 문구 없는 단독 아파트 중 최저가율 낮은 순."""
    cand = [g for g in groups if not g['risk'] and g['n'] == 1 and g['lead']['type'] == '아파트'
            and not any(w in notes.get(g['lead']['no'], '') for w in CAUTION)]
    cand.sort(key=lambda g: (g['rate'], not g['lead'].get('pc'), -g['fails'], abs(g['lead']['m2'] - 84.9)))
    return cand[0] if cand else None


def picks(items, k=4, notes=None):
    by = defaultdict(list)
    for i in items:
        by[i['ck']].append(i)
    groups = []
    for ck, xs in by.items():
        lead = min(xs, key=lambda x: x['g'])
        fails = sum(1 for h in lead['hist'] if h[1] == '유찰')
        groups.append(dict(xs=xs, lead=lead, n=len(xs), risk=lead['risk'] == 'risk', rate=round(lead['m'] / lead['g'] * 100), fails=fails))
    apt = best_apt(groups, notes or {})
    safe = [g for g in groups if not g['risk'] and g is not apt]
    k -= 1 if apt else 0
    multi = sorted([g for g in safe if g['n'] >= 3], key=lambda g: -g['n'])[:2]
    rest = sorted([g for g in safe if g not in multi], key=lambda g: (g['rate'], -g['lead']['g']))
    chosen = ([apt] if apt else []) + multi + rest[:k - len(multi)]
    risky = sorted([g for g in groups if g['risk']], key=lambda g: g['rate'])[:1]
    out = []
    for g in chosen + risky:
        L = g['lead']
        if g is apt:
            bad, tag = False, '🏙 볼만한 아파트'
            cm = (f"{g['fails']}회 유찰. " if g['fails'] else '첫 입찰. ') + '인수 권리 표시 없음'
        elif g['risk']:
            tag, bad = '⚠️ 싸 보이지만 주의', True
            cm = f"{g['fails']}회 유찰. 임차인 보증금 인수 위험이 있어요. 매각물건명세서 확인 필수"
        else:
            bad = False
            tag = f"🏢 한 건물 {g['n']}호실" if g['n'] >= 3 else ('🏙 아파트' if L['type'] == '아파트' else f"📉 최저가 {g['rate']}%")
            cm = (f"{g['fails']}회 유찰. " if g['fails'] else '첫 입찰. ') + '인수 권리 표시 없음'
        if g['n'] >= 2:
            m2s = [x['m2'] for x in g['xs']]
            name = f"{L['dong']} {g['n']}호실 ({L['addr'].rsplit(' ', 1)[0].split(' ', 2)[-1]})"
            sub = f"{min(m2s):g}~{max(m2s):g}㎡ · {L['no']}"
        else:
 
            name = L['name'] if L['name'].startswith(L['dong']) else f"{L['dong']} {L['name']}"
            sub = f"{L['m2']:g}㎡ · {L['type']} · {L['no']}"
        out.append(dict(tag=tag, bad=bad, name=name, sub=sub, g=L['g'], m=L['m'], rate=max(1, g['rate']), cm=cm, day=f"{int(L['date'][4:6])}/{int(L['date'][6:])} {wd(L['date'])}", multi=g['n'] >= 2, pc=L.get('pc'), lim=L.get('lim')))
    return out


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Noto Sans CJK KR','Noto Sans KR',sans-serif;background:#f1f2ec;width:720px}
.wrap{padding:36px 32px 28px}.head{background:#1e4d3a;color:#fff;border-radius:22px;padding:28px 30px}
.brand{font-size:20px;opacity:.8}.title{font-size:40px;font-weight:900;margin:6px 0 4px}.date{font-size:22px;color:#f2c94c;font-weight:700}
.tot{margin-top:16px;font-size:20px}.tot b{font-size:34px;color:#f2c94c}
.tbl{margin-top:14px;background:rgba(255,255,255,.1);border-radius:14px;padding:6px 18px}
.r{display:grid;grid-template-columns:150px 1fr 120px 120px;align-items:center;padding:12px 0;border-bottom:1px solid rgba(255,255,255,.15);font-size:19px}
.r:last-child{border:0}.r b{font-size:24px}.r b small{font-size:17px;opacity:.8}.r span{opacity:.75;font-size:17px}
.r em{font-style:normal;text-align:right}.r i{font-style:normal;font-weight:900;font-size:24px;color:#f2c94c}
.stat{margin-top:16px;background:rgba(255,255,255,.12);border-radius:12px;padding:12px 16px;font-size:19px}.stat b{font-size:26px;color:#f2c94c}
.sec{font-size:24px;font-weight:900;color:#1e4d3a;margin:26px 4px 0}
.item{background:#fff;border-radius:18px;padding:22px 24px;margin-top:14px;box-shadow:0 2px 0 #dde2d6}
.top{display:flex;justify-content:space-between;align-items:center}
.tag{background:#fbf1da;color:#b35c00;font-weight:800;font-size:18px;padding:5px 12px;border-radius:20px}.tag.bad{background:#ffe3e3;color:#c92a2a}
.day{color:#1e4d3a;font-weight:700;font-size:18px;border:2px solid #1e4d3a;padding:3px 12px;border-radius:20px}
.name{font-size:27px;font-weight:900;color:#222;margin-top:12px}.sub{font-size:17px;color:#888;margin-top:3px}
.price{display:flex;align-items:flex-end;gap:14px;margin-top:14px}.price small{display:block;font-size:15px;color:#999}
.g{font-size:22px;color:#999;text-decoration:line-through}.m{font-size:30px;color:#c2571a}.arrow{font-size:24px;color:#ccc;padding-bottom:4px}
.rate{margin-left:auto;background:#c2571a;color:#fff;font-weight:900;font-size:22px;padding:6px 14px;border-radius:12px}
.pcl{margin-top:12px;background:#e6f0ea;border-radius:10px;padding:9px 14px;font-size:18px;color:#1e4d3a}.pcl b{font-weight:900}
.cm{margin-top:12px;font-size:18px;color:#555}.cm.bad{color:#c92a2a;font-weight:700}
.foot{margin-top:20px;background:#1e4d3a;color:#fff;border-radius:18px;padding:20px 24px;font-size:19px;line-height:1.6}.foot b{color:#f2c94c}
.src{text-align:center;font-size:14px;color:#a39a8c;margin-top:14px}"""


def item_html(p):
    e = H.escape
    return f"""<div class=item><div class=top><span class="tag{' bad' if p['bad'] else ''}">{e(p['tag'])}</span><span class=day>{e(p['day'])}</span></div>
<div class=name>{e(p['name'])}</div><div class=sub>{e(p['sub'])}</div>
<div class=price><div><small>감정가{' (최저 호실)' if p['multi'] else ''}</small><b class=g>{eok(p['g'])}</b></div><div class=arrow>→</div><div><small>최저가</small><b class=m>{eok(p['m'])}</b></div><div class=rate>{p['rate']}%</div></div>
{f"<div class=pcl>공시가격 <b>{eok(p['pc'])}</b>" + (f" · 전세보증 한도 약 <b>{eok(p['lim'])}</b>" if p.get('lim') else '') + "</div>" if p.get('pc') else ''}
<div class="cm{' bad' if p['bad'] else ''}">{e(p['cm'])}</div></div>"""


def page(head, body, asof):
    return f"""<!DOCTYPE html><html><head><meta charset=utf-8><style>{CSS}</style></head><body><div class=wrap>{head}{body}
<div class=foot>📋 날짜별 전체 목록 · 사건 상세는 <b>{SITE}</b><br>🔑 낙찰 후 <b>명도 · 수리 · 임대 · 주택관리</b> 상담은 <b>다나와공인중개사</b></div>
<div class=src>출처: 법원경매정보(courtauction.go.kr) · {asof[:4]}.{asof[4:6]}.{asof[6:]} 조회 · 기일 변경·취하 가능, 입찰 전 원문 확인</div></div></body></html>"""


def render(html_str, png):
    from playwright.sync_api import sync_playwright
    tmp = png + '.html'
    open(tmp, 'w').write(html_str)
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 720, 'height': 800}, device_scale_factor=1.5)
        pg.goto('file://' + os.path.abspath(tmp)); pg.wait_for_timeout(300)
        pg.screenshot(path=png, full_page=True); b.close()
    os.remove(tmp)


def daily(raw_path, date, png, asof=None):
    items, cases, dates = load(json.load(open(raw_path)))
    attach_prices(items, raw_path, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'prices.json'))
    asof = asof or date
    day = [i for i in items if i['date'] == date]
    sw = [i for i in day if i['suwon']]
    if not day:
        return None
    meta = next(d for d in dates if d['d'] == date)
    c = Counter(i['type'] for i in sw)
    summary = ' · '.join(f"{k} {v}" for k, v in c.most_common())
    head = f"""<div class=head><div class=brand>수원경매 데일리</div><div class=title>오늘의 수원 입찰 물건</div>
<div class=date>{date[:4]}.{date[4:6]}.{date[6:]} ({wd(date)}) 오전 10:00 · 수원지법 {meta['place']} · {meta['dept']}</div>
<div class=stat>오늘 수원시 주거용 물건 <b>{len(sw)}건</b> · 그 외(용인·화성·오산) {len(day) - len(sw)}건<br>{summary}</div></div>"""
    body = '<div class=sec>오늘 눈여겨볼 물건</div>' + ''.join(item_html(p) for p in picks(sw, notes=case_notes(raw_path)))
    render(page(head, body, asof), png)
    return dict(total=len(day), suwon=len(sw))


def weekly(raw_path, d1, d2, png, asof):
    items, cases, dates = load(json.load(open(raw_path)))
    attach_prices(items, raw_path, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'prices.json'))
    wk = [i for i in items if d1 <= i['date'] <= d2]
    ds = [d for d in dates if d1 <= d['d'] <= d2]
    rows = ''.join(f"<div class=r><b>{int(d['d'][4:6])}/{int(d['d'][6:])} <small>{wd(d['d'])}</small></b><span>{d['dept']}</span><em>수원 <i>{sum(1 for i in wk if i['date']==d['d'] and i['suwon'])}</i></em><em>그 외 <i>{sum(1 for i in wk if i['date']==d['d'] and not i['suwon'])}</i></em></div>" for d in ds)
    s = sum(1 for i in wk if i['suwon'])
    head = f"""<div class=head><div class=brand>수원경매 위클리</div><div class=title>다음 주 수원 입찰 예정</div>
<div class=date>{d1[:4]}.{d1[4:6]}.{d1[6:]} ({wd(d1)}) ~ {int(d2[4:6])}.{int(d2[6:])} ({wd(d2)}) · 수원지방법원</div>
<div class=tot>주거용 물건 <b>{len(wk)}건</b> · 수원 {s}건 · 그 외 {len(wk) - s}건</div><div class=tbl>{rows}</div></div>"""
    body = '<div class=sec>이번 주 눈여겨볼 물건</div>' + ''.join(item_html(p) for p in picks([i for i in wk if i['suwon']], notes=case_notes(raw_path)))
    render(page(head, body, asof), png)
    return dict(total=len(wk), suwon=s, dates=[d['d'] for d in ds])


if __name__ == '__main__':
    if sys.argv[1] == 'daily':
        print(daily(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else None))
    else:
        print(weekly(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6]))
