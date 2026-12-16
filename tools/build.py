"""수원경매 데일리 사이트(index.html) 생성기.

사용법:  python3 tools/build.py data/raw.json index.html 20261216
  - data/raw.json : court_fetch.js 의 exportRaw() 결과(raw 그룹 리스트)
  - 마지막 인자는 조회 날짜(YYYYMMDD), 페이지 하단 출처 문구에 들어간다.

raw 그룹 형식:
  [no, dept, si, gu, dong, cs, dates, cnote, units, base, date, place, caseIns, ratios?]
  cs     = [사건명, 접수일, 청구금액, 전화, 최선순위, 매각결정일, 이용상태]
  dates  = ["YYYYMMDD:결과", ..., "YYYYMMDD"]   (마지막이 이번 매각기일)
  units  = [ser, type, name, m2, 감정가, unitIns, 실제가격배열|0]
  ratios = 대표 호실의 회차별 (실제 최저가 / 감정가) 배열. 없으면 30% 저감 규칙으로 계산.
"""
import json, re, sys, os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
NAME_RE = re.compile(r'(임차인|임차권자)\s+([가-힣]{2,4})(?=(이|가|의|에게|에\s*대하여|로부터|\)|,|\s))')
NOT_NAME = re.compile(r'^(보증금|전액|대항력|임차권|등기|주택|상가|확인서|포기|있음|없음|배당|우선|본건|해당)')
DAYS = '월화수목금토일'


def clean(s):
    s = s or ''
    s = re.sub(r'\((양도전\s*:\s*)?임차인\s*[가-힣]{2,4}\)', '(임차인)', s)
    return NAME_RE.sub(lambda m: m.group(0) if NOT_NAME.match(m.group(2)) else m.group(1), s)


def ymd(s):
    return f"{s[:4]}.{s[4:6]}.{s[6:]}" if s else ''


def risk_of(txt):
    has = re.search(r'인수|말소되지 않는', txt)
    waive = re.search(r'대항력(은|을)?\s?포기|대항력 포기', txt)
    return 'warn' if (has and waive) else ('risk' if has else '')


def geo_prices(gam, dates):
    p, out = gam, []
    for i, _ in enumerate(dates):
        if i > 0 and not dates[i - 1].endswith('매각'):
            p = (p * 7 // 10) // 1000 * 1000
        out.append(p)
    return out


def load(raw):
    items, cases, dates_meta = [], {}, {}
    for row in raw:
        no, dept, si, gu, dong, cs, dates, cnote, units, base, date, place, case_ins = row[:13]
        ratios = row[13] if len(row) > 13 else None
        nm, rcpt, clm, tel, first, dec, use = cs
        key = f"{no}@{date}"
        cases[key] = dict(nm=nm or '', rcpt=ymd(rcpt), clm=clm, tel=tel or '', first=clean(first), dec=ymd(dec),
                          loc='', use=clean(use), note=clean(cnote), base=base)
        dates_meta.setdefault(date, dict(d=date, dept=dept, place='광교신청사 101호 법정' if '광교' in (place or '') else '101호 법정'))
        # 대표 호실(실제가격이 실린 호실)이 30% 규칙과 맞는지 확인
        lead = next((u for u in units if len(u) > 6 and u[6]), None)
        use_ratio = bool(lead and ratios and any(abs(a - b) > 1000 for a, b in zip(lead[6], geo_prices(lead[4], dates))))
        for u in units:
            ser, typ, unm, m2, gam = u[:5]
            uins = u[5] if len(u) > 5 else 0
            real = u[6] if len(u) > 6 and u[6] else None
            if real:
                prices = real
            elif use_ratio:
                prices = [int(gam * r) // 1000 * 1000 for r in ratios]
            else:
                prices = geo_prices(gam, dates)
            hist = []
            for d, p in zip(dates, prices):
                a, _, res = d.partition(':')
                hist.append([ymd(a), res or '진행 예정', p])
            ins = clean(uins or case_ins or '')
            parts = base.split(' ')
            name = unm if len(units) == 1 else f"{' '.join(parts[2:]) if len(parts) > 2 else base} {unm}".strip()
            items.append(dict(no=no, ser=ser, dept=dept, si=si, gu=gu, dong=dong, type=typ, name=name,
                              addr=base + ('' if len(units) == 1 else ' ' + unm), m2=m2, g=gam, m=hist[-1][2] if hist else gam,
                              ins=ins, risk=risk_of(' '.join([cnote or '', ins])), hist=hist, suwon=si == '수원시', date=date, ck=key))
    return items, cases, sorted(dates_meta.values(), key=lambda x: x['d'])


def main(raw_path, out_path, asof):
    raw = json.load(open(raw_path))
    items, cases, dates = load(raw)
    data = dict(dates=dates, items=items, cases=cases)
    meta = dict(src=f"출처: 법원경매정보(courtauction.go.kr), {asof[:4]}년 {int(asof[4:6])}월 {int(asof[6:])}일 조회. 기일 변경·취하가 있을 수 있으니 원문을 꼭 확인하세요.")
    tpl = open(os.path.join(HERE, 'site_template.html')).read()
    open(out_path, 'w').write(tpl.replace('__DATA__', json.dumps(data, ensure_ascii=False)).replace('__META__', json.dumps(meta, ensure_ascii=False)))
    leaks = set(re.findall(r'(?:임차인|임차권자)\s+([가-힣]{3})(?=[이가의])', json.dumps(data, ensure_ascii=False))) - {'보증금'}
    print('dates', [d['d'] for d in dates])
    print('items', len(items), dict(Counter((i['date'], '수원' if i['suwon'] else '그외') for i in items)))
    print('risk', dict(Counter(i['risk'] for i in items)), 'possible name leaks', leaks or 'none')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
