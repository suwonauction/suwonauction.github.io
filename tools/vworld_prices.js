// 수원경매 데일리 — 브이월드 공시가격 조회 도구
// 사용법: https://suwonauction.github.io 를 연 탭에서 이 파일을 실행한 뒤
//   PRICE.run('인증키')          data/raw.json 의 주거용 물건 공시가격 조회 (백그라운드, 요청 간 0.3초)
//   PRICE.status()               진행 상황
//   PRICE.chunks()               결과를 window.PRICE_CHUNKS 에 8KB 이하 조각으로 저장, 개수 반환
// 인증키는 suwonauction.github.io 도메인으로 등록돼 있어 이 사이트 탭에서만 동작한다. 인증키를 저장소에 넣지 말 것.
(() => {
  const jsonp = url => new Promise((res, rej) => {
    const cb = 'cb' + Math.random().toString(36).slice(2), s = document.createElement('script');
    window[cb] = d => { res(d); delete window[cb]; s.remove(); };
    s.src = url + (url.includes('?') ? '&' : '?') + 'callback=' + cb; s.onerror = () => rej('script error');
    document.head.appendChild(s); setTimeout(() => rej('timeout'), 10000);
  });
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const P = window.PRICE_STATE = {done: false, res: {}, log: [], n: 0, total: 0};
  const norm = s => String(s || '').replace(/동$/, '').replace(/^제/, '').replace(/^에이$/, 'A').replace(/^비$/, 'B').replace(/^씨$/, 'C').trim();
  const hoN = s => String(s).replace(/호$/, '').replace(/^비/, 'B').replace(/^b/, 'B');
  window.PRICE = {
    run(KEY, yearNow) {
      const Y = String(yearNow || new Date().getFullYear());
      const D = 'https://suwonauction.github.io';
      const S = async (q, cat) => { const d = await jsonp(`https://api.vworld.kr/req/search?service=search&request=search&version=2.0&size=1&page=1&type=address&category=${cat}&format=json&errorformat=json&key=${KEY}&query=${encodeURIComponent(q)}`).catch(() => null); return d?.response?.result?.items?.[0]?.id || null; };
      const A = async (pnu, yr) => { const d = await jsonp(`https://api.vworld.kr/ned/data/getApartHousingPriceAttr?key=${KEY}&domain=${D}&pnu=${pnu}&stdrYear=${yr}&format=json&numOfRows=1000&pageNo=1`).catch(() => null); return d?.apartHousingPrices?.field || []; };
      const I = async (pnu, yr) => { const d = await jsonp(`https://api.vworld.kr/ned/data/getIndvdHousingPriceAttr?key=${KEY}&domain=${D}&pnu=${pnu}&stdrYear=${yr}&format=json&numOfRows=100&pageNo=1`).catch(() => null); return d?.indvdHousingPrices?.field || []; };
      (async () => {
        const raw = await fetch('/data/raw.json?v=' + Date.now()).then(r => r.json());
        P.total = raw.length;
        for (const g of raw) {
          const [no, , , , , , , , units, base, date] = g, gk = no + '@' + date, types = new Set(units.map(u => u[1]));
          P.n++;
          if ([...types].every(t => t === '오피스텔' || t === '생숙')) continue;
          const addr = '경기도 ' + base.replace(/\s*\(.*\)$/, '');
          const parts = addr.split(' '), isParcel = /^\d+(-\d+)?$/.test(parts.slice(-1)[0]) && /[동리가]$/.test(parts.slice(-2)[0]);
          let pnu = await S(addr, isParcel ? 'parcel' : 'road'); await sleep(300);
          if (!pnu) { const a2 = parts.slice(0, -1).join(' '); pnu = await S(a2, isParcel ? 'parcel' : 'road') || await S(a2, isParcel ? 'road' : 'parcel'); await sleep(300); }
          if (!pnu) { P.log.push(gk + ' 필지 못 찾음: ' + addr); continue; }
          const isApt = [...types].some(t => !['단독/다가구', '오피스텔', '생숙'].includes(t));
          let yr = Y, rec = isApt ? await A(pnu, yr) : await I(pnu, yr); await sleep(300);
          if (!rec.length) { yr = String(+Y - 1); rec = isApt ? await A(pnu, yr) : await I(pnu, yr); await sleep(300); }
          for (const u of units) {
            const k = gk + '|' + u[0];
            if (u[1] === '오피스텔' || u[1] === '생숙') continue;
            if (u[1] === '단독/다가구') { if (rec[0]) P.res[k] = [+(rec[0].housePc || rec[0].pblntfPc || 0), +yr]; else P.log.push(k + ' 개별주택가격 없음'); continue; }
            const nm = String(u[2]), ho = (nm.match(/([Bb비]?\d+)호/) || [])[1], dg = (nm.match(/(\S+?)동\s/) || [])[1];
            let c = rec.filter(r => ho && hoN(r.hoNm) === hoN(ho));
            if (new Set(c.map(r => r.dongNm)).size > 1 && dg) { const cd = c.filter(r => norm(r.dongNm) === norm(dg)); if (cd.length) c = cd; }
            if (new Set(c.map(r => r.pblntfPc)).size > 1 && u[3]) { const ca = c.filter(r => Math.abs(+r.prvuseAr - u[3]) < 0.6); if (ca.length) c = ca; }
            if (c.length && new Set(c.map(r => r.pblntfPc)).size === 1) P.res[k] = [+c[0].pblntfPc, +yr];
            else P.log.push(k + ' 호실 매칭 ' + c.length + '건');
          }
        }
        P.done = true;
      })();
      return 'price lookup started';
    },
    status() { return {done: P.done, groups: P.n + '/' + P.total, found: Object.keys(P.res).length, log: P.log.slice(-8)}; },
    chunks() {
      const e = Object.entries(P.res), out = []; let cur = {};
      for (const [k, v] of e) { cur[k] = v; if (JSON.stringify(cur).length > 8000) { out.push(JSON.stringify(cur)); cur = {}; } }
      if (Object.keys(cur).length) out.push(JSON.stringify(cur));
      window.PRICE_CHUNKS = out; return {chunks: out.length, found: e.length};
    }
  };
  return 'PRICE ready';
})();
