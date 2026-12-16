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
# 그 밖의 권리자(가등기권자·유치권자·소유자 등) 뒤에 오는 세 글자 이름. 성씨로 시작할 때만 이름으로 본다.
# court_fetch.js 의 ROLE_RE 와 같은 규칙이므로 고칠 때는 두 곳을 함께 고친다.
ROLES = '임차인|임차권자|가등기권자|저당권자|전세권자|지상권자|유치권자|질권자|가처분권자|가압류권자|압류권자|채권자|채무자|소유자|공유자|점유자|신고인|신청인|양수인|양도인|전세권설정자'
SURNAMES = '김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용'
NAME3 = rf'[{SURNAMES}][가-힣]{{2}}'
PARTICLE = r'(?=(?:이|가|은|는|을|를|의|과|와|에게|에\s*대하여|로부터|으로부터|\s*외\s*\d|[),.:(\s]|$))'
ROLE_RE = re.compile(rf'({ROLES})(\s*[:：]\s*|\s+)({NAME3}){PARTICLE}')
ROLE_NOT_NAME = re.compile(r'^(?:보증|임차|임대|배당|우선|전입|전세|신청|신고|소유|공유|유치|주식|유한회|국민|농업|권리|채권|채무|지분|변제|변경|명의|인도|인수|이외|전원의|전원이|전부|전액|현황|현재|주장|주소|주택|주거|제출|제3|추가|성명|미상|임의|조합|한국토|한국주|서울보|중소|연락|진술|위임|방문|공사|공동|강제|명도|양도|양수|민사|변동|선순|설정|소송|소재|손해|정비|조사|주민|지급|추후|표시|현장|기재|기존|기타|반환|방법|여부|연체|위반|위치|은행|인정|임료|차임|차량|표제|허위|하여|하였|하는|하고|모두|본인|나머|어느|위의|국세|국가|조세채|(?:이유|이상|이하|이미|이의|이전|이사|이용|이자|이행|한정|한편|최고|최선|원인|서류|서면|장기|장소|조건|전화|정당|정보|제시|진행|지위|유무|성립|확인|전체|전유)[이가은는을를의에로과와도만된한할함하되적인])')


def clean(s):
    s = s or ''
    s = re.sub(r'\((양도전\s*:\s*)?임차인\s*[가-힣]{2,4}\)', '(임차인)', s)
    s = NAME_RE.sub(lambda m: m.group(0) if NOT_NAME.match(m.group(2)) else m.group(1), s)
    return ROLE_RE.sub(lambda m: m.group(0) if ROLE_NOT_NAME.match(m.group(3)) else m.group(1), s)


# 검사용: 지우는 규칙보다 넓게 본다(2~4글자, 조사 무관). 걸린 문구는 사람이 보고 이름이면 raw.json 에서 지운다.
CHECK_RE = re.compile(rf'(?:{ROLES})(?:\s*[:：]\s*|\s+)([{SURNAMES}][가-힣]{{1,3}})(?![가-힣]{{3}})')


def find_names(s):
    return {m.group(0) for m in CHECK_RE.finditer(s) if not ROLE_NOT_NAME.match(m.group(1)) and not NOT_NAME.match(m.group(1))}


def merge_units(units):
    """일괄매각은 같은 물건번호가 지번별로 여러 번 실릴 수 있다. 물건번호당 하나로 합친다(면적은 큰 값)."""
    out = {}
    for u in units:
        if u[0] not in out:
            out[u[0]] = list(u)
            continue
        k = out[u[0]]
        k[3] = max(k[3] or 0, u[3] or 0)
        if len(u) > 6 and u[6] and not (len(k) > 6 and k[6]):
            k[:] = (k + [0] * 7)[:6] + [u[6]]
    return list(out.values())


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
        units = merge_units(units)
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


def attach_prices(items, raw_path, prices_path=None):
    """공시가격(브이월드) 붙이기. prices.json: {"사건번호@입찰일|물건번호": [공시가격, 기준연도]}"""
    pp = prices_path or os.path.join(os.path.dirname(os.path.abspath(raw_path)), 'prices.json')
    prices = json.load(open(pp)) if os.path.exists(pp) else {}
    for i in items:
        v = prices.get(f"{i['ck']}|{i['ser']}")
        if v and v[0]:
            i['pc'], i['pcy'] = v[0], v[1]
            if i['type'] in ('아파트', '다세대', '원룸'):
                i['lim'] = i['pc'] * 126 // 100
    return items


def main(raw_path, out_path, asof):
    raw = json.load(open(raw_path))
    # 지난 입찰일은 사이트에서 뺀다 (주간 데이터가 누적돼도 오늘 이후만 보이게)
    raw = [r for r in raw if r[10] >= asof]
    items, cases, dates = load(raw)
    attach_prices(items, raw_path)
    data = dict(dates=dates, items=items, cases=cases)
    meta = dict(src=f"출처: 법원경매정보(courtauction.go.kr), {asof[:4]}년 {int(asof[4:6])}월 {int(asof[6:])}일 조회. 기일 변경·취하가 있을 수 있으니 원문을 꼭 확인하세요.")
    tpl = open(os.path.join(HERE, 'site_template.html')).read()
    open(out_path, 'w').write(tpl.replace('__DATA__', json.dumps(data, ensure_ascii=False)).replace('__META__', json.dumps(meta, ensure_ascii=False)))
    leaks = set(re.findall(r'(?:임차인|임차권자)\s+([가-힣]{3})(?=[이가의])', json.dumps(data, ensure_ascii=False))) - {'보증금'}
    for c in cases.values():
        leaks |= find_names(' / '.join([c['note'], c['first'], c['use']]))
    for it in items:
        leaks |= find_names(it['ins'])
    print('dates', [d['d'] for d in dates])
    print('items', len(items), dict(Counter((i['date'], '수원' if i['suwon'] else '그외') for i in items)))
    print('prices', sum(1 for i in items if i.get('pc')), 'of', len(items))
    print('risk', dict(Counter(i['risk'] for i in items)), 'possible name leaks', leaks or 'none')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
