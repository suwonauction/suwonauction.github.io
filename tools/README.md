# 수원경매 데일리 자동화 도구

- `court_fetch.js` : 법원경매정보 페이지 탭에서 실행하는 조회 도구 (요청 간 3초, 동시 요청 금지, 차단 응답 시 즉시 중단)
- `build.py`       : `data/raw.json` → `index.html`
- `cards.py`       : 카톡방용 데일리/주간 카드 PNG
- `site_template.html` : 사이트 틀

`data/raw.json` 은 가장 최근 주간 조회 결과(금요일 갱신)이며 데일리 작업이 재사용한다.
