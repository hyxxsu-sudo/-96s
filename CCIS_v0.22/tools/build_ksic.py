"""Usage: python tools/build_ksic.py official.hwp official_crosswalk.xlsx output.json
Build dependencies: olefile, openpyxl. The runtime only reads the resulting JSON.
"""
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

import olefile
import openpyxl


def paragraphs(path):
    with olefile.OleFileIO(path) as document:
        streams = [p for p in document.listdir() if p[0] == 'BodyText']
        for stream in sorted(streams, key=lambda p: int(p[1][7:])):
            data = zlib.decompress(document.openstream(stream).read(), -15)
            pos = 0
            while pos < len(data):
                header, = struct.unpack_from('<I', data, pos)
                pos += 4
                size = header >> 20
                if size == 4095:
                    size, = struct.unpack_from('<I', data, pos)
                    pos += 4
                if header & 1023 == 67:
                    yield data[pos:pos + size].decode('utf-16le').strip()
                pos += size


def normalized(name):
    return re.sub(r'\s+', '', name).replace('ㆍ', '·').replace('․', '·')


def build(manual, crosswalk):
    text = '\n'.join(paragraphs(manual))
    table = text.split('Numerical List of Titles', 1)[1].split('Ⅲ 분류항목 명칭', 1)[0]
    lines = table.split('\n')
    sections, divisions, names = {}, {}, {}
    for i, line in enumerate(lines):
        match = re.fullmatch(r'([A-U]) (.+)\(.*\)', line)
        if match:
            section, name = match.groups()
            sections[section] = name.strip()
        if re.fullmatch(r'\d{2,5}', line):
            names[line] = lines[i + 1]
            divisions[line[:2]] = section
    book = openpyxl.load_workbook(crosswalk, read_only=True)
    rows = book['신구연계표'].iter_rows(min_row=3, values_only=True)
    leaves = {code: name.strip() for code, name, *_ in rows if code}
    assert len(sections) == 21 and len(leaves) == 1205
    assert set(leaves) == {key for key in names if len(key) == 5}
    for code, name in leaves.items():
        assert normalized(names[code]) == normalized(name), code
        assert all(code[:n] in names for n in (2, 3, 4))
    names.update(leaves)
    return dict(revision=11, effective='2024-07-01', sections=sections,
                division_sections=divisions, names=names,
                source_sha256=[hashlib.sha256(p.read_bytes()).hexdigest() for p in (manual, crosswalk)])


if __name__ == '__main__':
    manual, crosswalk, output = map(Path, sys.argv[1:])
    output.write_text(json.dumps(build(manual, crosswalk), ensure_ascii=False, indent=2), encoding='utf-8')
