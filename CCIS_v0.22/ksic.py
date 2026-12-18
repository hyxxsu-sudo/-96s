"""Official KSIC 11 lookup, with the original 21-code synthetic sampling frame."""
import json
from pathlib import Path

OFFICIAL = json.loads(Path(__file__).with_name('ksic11.json').read_text(encoding='utf-8'))

CATALOG = {
 '제조업': ('C','제조업', {'26111':'메모리용 전자집적회로 제조업','26310':'컴퓨터 제조업','26410':'유선 통신장비 제조업'}),
 '도소매업': ('G','도매 및 소매업', {'46311':'과실류 도매업','46313':'육류 도매업','46325':'커피 및 차류 도매업'}),
 '건설업': ('F','건설업', {'41111':'단독 주택 건설업','41122':'제조업 및 유사 산업용 건물 건설업','41221':'도로 건설업'}),
 '정보통신업': ('J','정보통신업', {'58221':'시스템 소프트웨어 개발 및 공급업','58222':'응용 소프트웨어 개발 및 공급업','62010':'컴퓨터 프로그래밍 서비스업'}),
 '운수업': ('H','운수 및 창고업', {'49301':'일반 화물 자동차 운송업','49302':'개인 화물 자동차 운송업','52109':'기타 보관 및 창고업'}),
 '전문서비스업': ('M','전문, 과학 및 기술 서비스업', {'71531':'경영 컨설팅업','71310':'광고 대행업','72129':'기타 엔지니어링 서비스업'}),
 '사업지원업': ('N','사업시설 관리, 사업 지원 및 임대 서비스업', {'74100':'사업시설 유지·관리 서비스업','74211':'건축물 일반 청소업','75110':'고용 알선업'}),
}
SECTION_INDUSTRIES = {entry[0]: industry for industry, entry in CATALOG.items()}


def record(industry, code, origin):
    if not isinstance(code, str) or len(code) != 5 or code not in OFFICIAL['names']:
        raise ValueError('Unknown KSIC 11 subclass')
    section = OFFICIAL['division_sections'][code[:2]]
    if industry != SECTION_INDUSTRIES.get(section, '기타'):
        raise ValueError('KSIC section and evaluation industry mismatch')
    names = OFFICIAL['names']
    return dict(ksic=section, ksic_section_name=OFFICIAL['sections'][section],
                ksic_division=code[:2], ksic_division_name=names[code[:2]],
                ksic_group=code[:3], ksic_group_name=names[code[:3]],
                ksic_class=code[:4], ksic_class_name=names[code[:4]],
                ksic_code=code, ksic_name=names[code], ksic_revision=11, ksic_origin=origin)


def full_catalog():
    for code in OFFICIAL['names']:
        if len(code) == 5:
            section = OFFICIAL['division_sections'][code[:2]]
            industry = SECTION_INDUSTRIES.get(section, '기타')
            yield dict(industry=industry, **record(industry, code, 'user_entered'))


def assign(f,i):
 codes=CATALOG[f['industry']][2]; code=list(codes)[(i//7)%len(codes)]
 f.update(record(f['industry'],code,'synthetic'))
def validate(f,required=False):
 code=f.get('ksic_code')
 if not code:
  if required or any(k.startswith('ksic_') for k in f):raise ValueError('KSIC detailed code required')
  if f['industry'] in CATALOG and f.get('ksic',CATALOG[f['industry']][0])!=CATALOG[f['industry']][0]:raise ValueError('KSIC section mismatch')
  return
 if not isinstance(code,str) or f.get('ksic_origin') not in ('synthetic','user_entered'):raise ValueError('Invalid KSIC code or origin')
 try: expected=record(f['industry'],code,f['ksic_origin'])
 except KeyError:raise ValueError('KSIC code outside supported catalog or industry mismatch')
 for key, value in expected.items():
  if key in ('ksic_division_name', 'ksic_group_name', 'ksic_class_name') and key not in f:
   continue  # v0.15-v0.17 stored the codes alone.
  if key == 'ksic_name' and f.get(key) == CATALOG.get(f['industry'], ('', '', {}))[2].get(code) and f.get(key):
   continue  # Preserve the three legacy spacing / middle-dot variants.
  if f.get(key) != value:
   raise ValueError('KSIC hierarchy mismatch: ' + key)
