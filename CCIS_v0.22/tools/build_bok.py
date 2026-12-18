"""Extract published cells. python tools/build_bok.py bok24.pdf bok25.pdf output.json
Build dependency: pymupdf. Page numbers are one-based PDF pages (including covers).
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import pymupdf

SECTIONS = 'CFGHJMN'
Q_PAGES = (778, 805, 808, 810, 815, 819, 821)
RATIO_PAGES = (9, 224, 241, 257, 278, 298, 310)
DIVISIONS = ('10-34', '41-42', '45-47', '49-52', '58-63', '71-73', '74-76')
METRICS = ('revenue_growth', 'asset_growth', 'ppe_growth', 'operating_margin',
           'net_margin', 'interest_coverage', 'debt_equity', 'borrowings_assets')
KOREAN = ('매출액증가율', '총자산증가율', '유형자산증가율', '매출액영업이익률',
          '매출액순이익률', '이자보상비율', '부채비율', '차입금의존도')
RATIO_CODES = {'506': 'revenue_growth', '501': 'asset_growth', '611': 'operating_margin',
               '707': 'debt_equity', '710': 'borrowings_assets'}
SOURCES = {2024: ('2025-10-29', '10094232'), 2025: ('2026-10-21', '11065774')}


def build(pdf24, pdf25):
    quantiles, aggregates = {}, {}
    with pymupdf.open(pdf24) as old, pymupdf.open(pdf25) as new:
        for section, page24, page25, divisions in zip(SECTIONS, Q_PAGES, RATIO_PAGES, DIVISIONS):
            page = old[page24 - 1].get_text()
            assert section + '.' in page and '중소기업' in page
            parts = re.split(r'([123])분위\s+', page)
            assert len(parts) == 49
            values = {}
            for i, metric in enumerate(METRICS):
                assert KOREAN[i] in re.sub(r'\s+', '', parts[i * 6])
                triple = []
                for j in range(3):
                    assert parts[i * 6 + j * 2 + 1] == str(j + 1)
                    cols = parts[i * 6 + j * 2 + 2].split()[:9]
                    triple.append(None if cols[2] == '*' else float(cols[2].replace(',', '')))
                numeric = [v for v in triple if v is not None]
                assert numeric == sorted(numeric)
                values[metric] = triple
            quantiles[section] = dict(pdf_page=page24, values=values)
            sheet = new[page25 - 1]
            assert section + divisions in sheet.get_text() and '종합' in re.sub(r'\s+', '', sheet.get_text())
            cells = sheet.get_textbox(pymupdf.Rect(sheet.rect.width * .51, 0, sheet.rect.width, sheet.rect.height))
            values = {}
            for code, metric in RATIO_CODES.items():
                match = re.search(r'^' + code + r'\n(?:[^0-9#\n]+\n)+(-?[\d,.]+)\n(-?[\d,.]+)\n(-?[\d,.]+)$', cells, re.M)
                assert match, (page25, code)
                values[metric] = float(match[3].replace(',', ''))
            aggregates[section] = dict(pdf_page=page25, divisions=divisions, values=values)
    result = {}
    for year, observations, path in [(2024, quantiles, pdf24), (2025, aggregates, pdf25)]:
        published, ntt = SOURCES[year]
        result[year] = dict(published=published, unit='percent', ksic_revision=11,
                            source=f'https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId={ntt}',
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest(), sections=observations)
    return result


if __name__ == '__main__':
    pdf24, pdf25, output = map(Path, sys.argv[1:])
    output.write_text(json.dumps(build(pdf24, pdf25), ensure_ascii=False, indent=2), encoding='utf-8')
