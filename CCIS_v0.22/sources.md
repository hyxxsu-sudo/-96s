# v0.10 실측 자료 출처
- 한국은행 2024년 연간 기업경영분석 결과, 2025-10-29, https://www.bok.or.kr/portal/bbs/B0000501/view.do?menuNo=201264&nttId=10094231 : 보도자료 요약 표 제조업 2024 열 및 해설 성장성. 매출성장 4.6%, 자산성장 7.2%, 영업이익률 5.1%, 부채비율 75.8%, 차입의존 22.3%. 검색에서 확인한 공식 PDF 텍스트 기반 전사이며 원본 표 시각 대조는 미실시. 비율 단위로 저장. 전국 제조업 법인 집계, 기업별 분위수 아님.
- https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId=10094232 : 분위수 통계 존재 확인, 수치 미수집.
- https://opendart.fss.or.kr/disclosureinfo/fnltt/dwld/main.do : IFRS XBRL 제출 상장 및 일부 비상장 기업 자료 제공 확인. 개별 원천 미수집. 정정 공시와 공표 시점, 연결/별도 및 업종 매핑 검증 필요. 전체 중소기업 대표 표본으로 사용 금지.
- KSIC C 및 제조업 명칭 동시 일치, 법인만 비교. 다른 업종/연도 대체 금지. 기존 전국 통계 별도 유지. 개인기업은 신규 업종 비교 제외.

## KSIC v0.15
- 제11차 시행일 및 제조업 중분류: https://www.suwon.go.kr/sw-www/deptHome/dep_eco/eco02/eco08_02/eco08_04_02.jsp
- 대분류: https://mods.go.kr/boardDownload.es?bid=5145&list_no=436586&seq=4
- 세세분류 일부 대조: https://ifactoryhub.com/업종별-업종코드한국표준산업분류-11차-상세-리스트/ (민간 재게시), https://gmi.go.kr/html/cmmntry/06/commentary060011.html (녹색분류 연계표), 중소기업중앙회 제11차 표준산업분류 기준 자료(전자/소프트웨어). 공식 전체 원본 미확보, 일부 코드만 수록. 가상기업 부여 자체는 합성 가정.

## v0.16 추가 조사
- https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId=10094232 : 2024 해설/통계편, 분위수 부록. 해설상 11차 KSIC 적용, 중기업/소기업 구분.
- https://www.bok.or.kr/portal/bbs/E0001496/view.do?menuNo=400222&nttId=10095208 : 영문판 2025-12-18.
- https://www.bok.or.kr/portal/main/contents.do?menuNo=200455 : 2025 통계편 2026-10-21 공개 목록 확인. 원본 수치 미수집.

## v0.18 공식 원문 대조와 적용 범위

- 통계청 고시 제2024-203호 게시물의 정오사항 반영 해설서 Ⅱ 분류항목표에서 21개 대분류, 77개 중분류, 234개 소분류, 501개 세분류, 1,205개 세세분류를 추출했다. 같은 게시물의 신구연계표 제11차 열과 세세분류 코드 집합·명칭을 전수 대조했다. 공백·가운뎃점 변형을 정규화해 일치 여부를 검증했고 세세분류 표시는 연계표 표기를 쓴다. [공식 고시](https://mods.go.kr/board.es?act=view&bid=107&list_no=430619&mid=a10403040000) · [해설서](https://mods.go.kr/boardDownload.es?bid=107&list_no=430619&seq=5) · [신구연계표](https://mods.go.kr/boardDownload.es?bid=107&list_no=430619&seq=7)
- 한국은행 2024년 기업경영분석 부록의 결산 2024년 종합 열에서 7개 업종의 매출·자산·유형자산 성장률, 영업·순이익률, 이자보상비율, 부채비율, 차입금의존도 Q25/Q50/Q75를 추출했다. PDF 파일 기준 778, 805, 808, 810, 815, 819, 821쪽이다. 2025-10-29 이후 공개. 원표의 별표는 JSON null로 보관한다. [2024년 해설 및 통계편](https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId=10094232)
- 2025년 책자형 통계편의 동일 업종 종합 표에서 결산 2025년 5개 지표를 추출했다. PDF 파일 기준 9, 224, 241, 257, 278, 298, 310쪽이다. 2026-10-21 이후 공개. 각각 KSIC C10~34, F41~42, G45~47, H49~52, J58~63, M71~73, N74~76이다. 전문서비스 비교는 연구개발업 M70을 제외한다. 비교용 표에는 해당 결산 재무가 입수된 법인만 포함한다. [2025년 통계편](https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId=11065774)
- `ksic11.json`과 `bok_industries.json`에 원문 SHA-256을 기록했다. 원문을 다시 내려받은 뒤 `tools/build_ksic.py` 및 `tools/build_bok.py`의 실행 예시로 값을 재추출할 수 있다. 한국은행 신규 참조 파일은 % 단위다. 기존 업종 비교 API의 비율 단위는 유지한다.
- 금융감독원 DART 삼성전자 2025 사업보고서, 2026-03-10 접수번호 20260310002820. III. 재무에 관한 사항 → 1. 요약재무정보에서 연결·별도 자산총계, 매출액, 영업이익 3개년을 각각 확인했다. 표의 백만원에 1,000,000을 곱해 원 단위로 저장했고 △를 음수로 변환했다. 과거 연도의 비교 열도 이 제출본의 공개일부터 제공한다. 이후 정정본을 자동 추적하지 않는다. [사업보고서](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260310002820) · [대조한 원표](https://dart.fss.or.kr/report/viewer.do?rcpNo=20260310002820&dcmNo=11104488&eleId=18&offset=355277&length=21300&dtd=dart4.xsd)

## 가상 사업자등록번호

개인과세사업자와 영리법인 본점, 국가·지방자치단체 유형 및 10자리 구조는 [국세청 사업자등록번호 부여체계](https://www.nts.go.kr/nts/na/ntt/selectNttInfo.do?mi=&nttSn=1386)를 따른다. 실제 발급 여부를 조회하지 않은 시연용 합성 번호다.

## 법인등록번호와 영리법인 지점

기본 시연 법인은 최초 등기관서 1101, 주식회사 유형 11, 일련번호를 사용했다. 실제 기업이나 대표자의 식별정보를 조회하지 않았다. [법인등록번호 구성 규칙 제2조](https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=00&joNo=0002&lsiSeq=279347&urlMode=lsScJoRltInfoR) · [등기관서별 분류번호](https://www.law.go.kr/LSW/flDownload.do?bylClsCd=110201&flSeq=157431525&gubun=) · [법인종류별 분류번호](https://law.go.kr/flDownload.do?bylClsCd=110201&flSeq=48536315&gubun=)

사업자등록번호 가운데 85는 영리법인 지점을 뜻한다. [국세청 부여체계](https://www.nts.go.kr/nts/na/ntt/selectNttInfo.do?mi=&nttSn=1386)
