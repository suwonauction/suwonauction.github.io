// 수원경매 데일리 — 법원경매정보(courtauction.go.kr) 조회 도구
// 사용법: 법원경매정보 물건상세검색 페이지를 연 탭에서 이 파일 전체를 javascript_tool로 실행한 뒤
//   SA.list('YYYYMMDD','YYYYMMDD')   목록 조회 (페이지당 3초 간격, 백그라운드)
//   SA.details()                      주거용 물건의 사건당 1건 상세 조회 (3초 간격, 백그라운드)
//   SA.status()                       진행 상황 확인
//   SA.exportChunks()                 결과를 13KB 이하 조각 배열로 만들어 window.SA_CHUNKS 에 저장, 개수 반환
//   window.SA_CHUNKS[i]               조각 하나씩 꺼내 작업공간으로 옮김
// 규칙: 동시 요청 금지, 요청 간 3초 이상, '차단'/'비정상' 응답이 오면 즉시 중단.
(() => {
  const H = {"Content-Type": "application/json;charset=UTF-8", "Accept": "application/json", "submissionid": "mf_wfm_mainFrame_sbm_selectGdsDtlSrch", "SC-Userid": "SYSTEM"};
  const GAP = 3000;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const S = window.SA_STATE = window.SA_STATE || {list: [], det: {}, log: [], stop: false, listDone: false, detDone: false};
  const blocked = m => /차단|비정상/.test(m || '');
  const INFO = {"rletDspslSpcCondCd":"","bidDvsCd":"000331","mvprpRletDvsCd":"00031R","cortAuctnSrchCondCd":"0004601","rprsAdongSdCd":"","rprsAdongSggCd":"","rprsAdongEmdCd":"","rdnmSdCd":"","rdnmSggCd":"","rdnmNo":"","mvprpDspslPlcAdongSdCd":"","mvprpDspslPlcAdongSggCd":"","mvprpDspslPlcAdongEmdCd":"","rdDspslPlcAdongSdCd":"","rdDspslPlcAdongSggCd":"","rdDspslPlcAdongEmdCd":"","cortOfcCd":"B000250","jdbnCd":"","execrOfcDvsCd":"","lclDspslGdsLstUsgCd":"","mclDspslGdsLstUsgCd":"","sclDspslGdsLstUsgCd":"","cortAuctnMbrsId":"","aeeEvlAmtMin":"","aeeEvlAmtMax":"","lwsDspslPrcRateMin":"","lwsDspslPrcRateMax":"","flbdNcntMin":"","flbdNcntMax":"","objctArDtsMin":"","objctArDtsMax":"","mvprpArtclKndCd":"","mvprpArtclNm":"","mvprpAtchmPlcTypCd":"","notifyLoc":"off","lafjOrderBy":"","pgmId":"PGJ151F01","csNo":"","cortStDvs":"1","statNum":1,"bidBgngYmd":"","bidEndYmd":"","dspslDxdyYmd":"","fstDspslHm":"","scndDspslHm":"","thrdDspslHm":"","fothDspslHm":"","dspslPlcNm":"","lwsDspslPrcMin":"","lwsDspslPrcMax":"","grbxTypCd":"","gdsVendNm":"","fuelKndCd":"","carMdyrMax":"","carMdyrMin":"","carMdlNm":"","sideDvsCd":""};
  const KEEP = new Set(['20101','20102','20103','20104','20105','20106','20109','20111','20110','21111']);
  const EXACT = new Set(['아파트','오피스텔','연립주택','다세대','단독주택','다가구주택','단독주택다가구','연립주택,다세대,빌라']);
  const txt = x => (x.pjbBuldList||'')+' '+(x.areaList||'')+' '+(x.mulBigo||'')+' '+(x.buldNm||'');
  const isHome = x => { if (x.lclsUtilCd !== '20000') return false; const c = x.sclsUtilCd, s = txt(x);
    if (KEEP.has(c)) return true; if (c === '21112') return /숙박/.test(s); if (EXACT.has(x.dspslUsgNm)) return true;
    return /오피스텔|주거용|도시형생활주택/.test(s); };
  const typ = x => { const c = x.sclsUtilCd, s = txt(x), u = x.dspslUsgNm;
    if (c === '21112' || /생활숙박|숙박시설/.test(s)) return '생숙';
    if (c === '20104' || u === '아파트') return '아파트';
    if (c === '20110' || c === '21111' || /오피스텔/.test(s) || u === '오피스텔') return '오피스텔';
    if (/원룸/.test(s)) return '원룸';
    if (c === '20105' || c === '20106' || /연립|다세대|빌라/.test(u)) return '다세대';
    return '단독/다가구'; };
  const dec = s => String(s||'').replace(/&apos;/g,"'").replace(/&amp;/g,'&').replace(/&quot;/g,'"').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/\s+/g,' ').trim();
  // 개인 이름 제거: "(양도전:임차인 홍길동)" → "(임차인)", "임차인 홍길동이" → "임차인이"
  const NOT_NAME = /^(보증금|전액|대항력|임차권|등기|주택|상가|확인서|포기|있음|없음|배당|우선|본건|해당)/;
  // 그 밖의 권리자 뒤 세 글자 이름 제거 (tools/build.py 의 ROLE_RE 와 같은 규칙)
  const ROLE_RE = /(임차인|임차권자|가등기권자|저당권자|전세권자|지상권자|유치권자|질권자|가처분권자|가압류권자|압류권자|채권자|채무자|소유자|공유자|점유자|신고인|신청인|양수인|양도인|전세권설정자)(\s*[:：]\s*|\s+)([김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용][가-힣]{2})(?=(?:이|가|은|는|을|를|의|과|와|에게|에\s*대하여|로부터|으로부터|\s*외\s*\d|[),.:(\s]|$))/g;
  const ROLE_NOT_NAME = /^(?:보증|임차|임대|배당|우선|전입|전세|신청|신고|소유|공유|유치|주식|유한회|국민|농업|권리|채권|채무|지분|변제|변경|명의|인도|인수|이외|전원의|전원이|전부|전액|현황|현재|주장|주소|주택|주거|제출|제3|추가|성명|미상|임의|조합|한국토|한국주|서울보|중소|연락|진술|위임|방문|공사|공동|강제|명도|양도|양수|민사|변동|선순|설정|소송|소재|손해|정비|조사|주민|지급|추후|표시|현장|기재|기존|기타|반환|방법|여부|연체|위반|위치|은행|인정|임료|차임|차량|표제|허위|하여|하였|하는|하고|모두|본인|나머|어느|위의|국세|국가|조세채|(?:이유|이상|이하|이미|이의|이전|이사|이용|이자|이행|한정|한편|최고|최선|원인|서류|서면|장기|장소|조건|전화|정당|정보|제시|진행|지위|유무|성립|확인|전체|전유)[이가은는을를의에로과와도만된한할함하되적인])/;
  const clean = s => dec(s).replace(/\((양도전\s*:\s*)?임차인\s*[가-힣]{2,4}\)/g,'(임차인)')
    .replace(/(임차인|임차권자)\s+([가-힣]{2,4})(?=(이|가|의|에게|에\s*대하여|로부터|\)|,|\s))/g,(m,a,b)=>NOT_NAME.test(b)?m:a)
    .replace(/\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.?\s*[가-힣]{2,4}(으로부터|로부터)/g,(m)=>m.replace(/[가-힣]{2,4}(으로부터|로부터)$/,'신고인으로부터'))
    .replace(ROLE_RE,(m,a,_,n)=>ROLE_NOT_NAME.test(n)?m:a);
  const RC = {'000':'매각준비','001':'매각','002':'유찰','003':'최고가매각허가결정'};

  window.SA = {
    list(from, to) {
      S.list = []; S.listDone = false; S.stop = false;
      (async () => {
        for (let p = 1; p <= 40 && !S.stop; p++) {
          const body = {dma_pageInfo: {pageNo: p, pageSize: 50, bfPageNo: "", startRowNo: (p-1)*50+1, totalCnt: "", totalYn: "Y", groupTotalCount: ""}, dma_srchGdsDtlSrchInfo: {...INFO, bidBgngYmd: from, bidEndYmd: to}};
          const r = await fetch('/pgj/pgjsearch/searchControllerMain.on', {method: 'POST', headers: H, body: JSON.stringify(body)}).then(r => r.json()).catch(e => ({message: String(e)}));
          if (r.status !== 200) { S.log.push('list p' + p + ': ' + r.message); if (blocked(r.message)) S.stop = true; break; }
          const rows = r.data?.dlt_srchResult || []; S.list.push(...rows);
          if (rows.length < 50) break; await sleep(GAP);
        }
        S.listDone = true;
      })();
      return 'list started';
    },
    homes() { return S.list.filter(isHome); },
    cases() { return [...new Map(this.homes().map(x => [x.srnSaNo + '@' + x.maeGiil, x])).values()]; },
    details(onlyCases) {
      S.detDone = false; S.stop = false;
      const todo = (onlyCases || this.cases()).filter(x => !S.det[x.srnSaNo + '|' + x.maemulSer]);
      (async () => {
        for (const x of todo) {
          if (S.stop) break;
          const b = {dma_srchGdsDtlSrch: {csNo: x.srnSaNo, cortOfcCd: "B000250", dspslGdsSeq: String(x.maemulSer), pgmId: "PGJ151F01", srchInfo: {}}};
          const r = await fetch('/pgj/pgj15B/selectAuctnCsSrchRslt.on', {method: 'POST', headers: H, body: JSON.stringify(b)}).then(r => r.json()).catch(e => ({message: String(e)}));
          if (r.status === 200 && r.data?.dma_result?.csBaseInfo) S.det[x.srnSaNo + '|' + x.maemulSer] = r.data.dma_result;
          else { S.log.push(x.srnSaNo + ': ' + r.message); if (blocked(r.message)) { S.stop = true; break; } }
          await sleep(GAP);
        }
        S.detDone = true;
      })();
      return 'details started: ' + todo.length;
    },
    status() { return {list: S.list.length, listDone: S.listDone, homes: this.homes().length, cases: this.cases().length, details: Object.keys(S.det).length, detDone: S.detDone, stopped: S.stop, log: S.log.slice(-5)}; },
    // raw 그룹 형식 (tools/build.py 와 동일):
    // [no, dept, si, gu, dong, cs, dates, cnote, units, base, date, place, caseIns]
    // cs = [사건명, 접수일, 청구금액, 전화, 최선순위, 매각결정일, 이용상태]; units = [ser, type, name, m2, 감정가, 0, 실제가격배열|0]
    exportRaw() {
      const cases = this.cases(), G = {}, missing = [];
      for (const x of this.homes()) {
        const gk = x.srnSaNo + '@' + x.maeGiil;
        const lead = cases.find(c => c.srnSaNo === x.srnSaNo && c.maeGiil === x.maeGiil);
        const d = S.det[lead.srnSaNo + '|' + lead.maemulSer];
        if (!d) { missing.push(gk); continue; }
        const addr = (x.printSt || '').replace('경기도 ', '').trim(), si = addr.split(' ')[0], gu = /^수원시/.test(addr) ? addr.split(' ')[1] : '';
        const tp = typ(x), mm = ((x.pjbBuldList || x.areaList || '').match(/([\d.]+)\s*㎡/) || [])[1];
        const m2 = tp !== '단독/다가구' && mm ? Math.round(parseFloat(mm) * 100) / 100 : +(x.maxArea || x.minArea || 0);
        const ho = (x.buldList || '').replace(/^\S*층/, '').trim();
        const nm = (x.buldNm ? x.buldNm + ' ' + ho : addr.split(' ').slice(-2).join(' ')).trim().slice(0, 40);
        const hist = (d.gdsDspslDxdyLst || []).filter(y => y.auctnDxdyKndCd === '01');
        if (!G[gk]) {
          const bi = d.csBaseInfo || {}, g = d.dspslGdsDxdyInfo || {};
          const dates = hist.map(y => y.dxdyYmd + (y.dxdyYmd < x.maeGiil && RC[y.auctnDxdyRsltCd] ? ':' + RC[y.auctnDxdyRsltCd] : ''));
          const a = (d.aeeWevlMnpntLst || []).map(z => dec(z.aeeWevlMnpntCtt)); const ins = clean(g.ndstrcRghCtt);
          G[gk] = [x.srnSaNo, x.jpDeptNm, si, gu, x.hjguDong || '', [bi.csNm, bi.csRcptYmd, bi.clmAmt, (bi.jdbnTelno || '').replace(/\(구내.*\)/, ''), clean(g.tprtyRnkHypthcStngDts).slice(0, 60), g.dspslDcsnDxdyYmd, clean(a.find(s => /이용/.test(s)) || '').slice(0, 45)], dates, clean(g.gdsSpcfcRmk || g.dspslGdsRmk || x.mulBigo).slice(0, 110), [], addr.replace(/\s+[^\s]*\d+층[^\s]*호.*$/, ''), x.maeGiil, x.maePlace, ins && ins !== '해당사항없음' ? ins.slice(0, 150) : 0];
          G[gk]._lead = lead.maemulSer; G[gk]._real = hist.map(y => +y.tsLwsDspslPrc); G[gk]._gam = +lead.gamevalAmt;
        }
        // 같은 사건의 다른 호실은 대표 호실의 실제 가격 비율로 계산하므로, 대표 호실만 실제가격을 싣는다
        const isLead = String(x.maemulSer) === String(G[gk]._lead);
        // 일괄매각은 같은 물건번호가 지번별로 여러 줄 나온다 → 물건번호당 하나로 합친다 (면적은 큰 값)
        const dup = G[gk][8].find(u => u[0] === +x.maemulSer);
        if (dup) { dup[3] = Math.max(dup[3], m2); continue; }
        G[gk][8].push([+x.maemulSer, tp, nm, m2, +x.gamevalAmt, 0, isLead ? G[gk]._real : 0]);
      }
      const out = Object.values(G).map(g => { if (g[8].length > 1) g[8].forEach(u => { const m = String(u[2]).match(/([^\s]*\d+호)$/); if (m) u[2] = m[1]; }); const real = g._real, gam = g._gam; return {row: g.slice(0, 13), real, gam}; });
      // 실제가격/감정가 비율을 사건 단위로 붙여 둔다 (build.py가 호실별 가격 계산에 사용)
      return {raw: out.map(o => { o.row[8].forEach(u => { if (!u[6]) u[6] = 0; }); o.row.push(o.real.map(v => +(v / o.gam).toFixed(6))); return o.row; }), missing};
    },
    exportChunks() {
      const {raw, missing} = this.exportRaw();
      const chunks = []; let cur = [];
      for (const g of raw) { cur.push(g); if (JSON.stringify(cur).length > 12000) { chunks.push(JSON.stringify(cur)); cur = []; } }
      if (cur.length) chunks.push(JSON.stringify(cur));
      window.SA_CHUNKS = chunks;
      return {chunks: chunks.length, sizes: chunks.map(c => c.length), groups: raw.length, missing};
    }
  };
  return 'SA ready';
})();
