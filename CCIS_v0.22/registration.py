"""Assign synthetic Korean business registration numbers to identified demo entities."""
import re
from collections import defaultdict


def check_digit(body):
    digits = list(map(int, body))
    total = sum(a * b for a, b in zip(digits, (1, 3, 7, 1, 3, 7, 1, 3, 5)))
    return str(-(total + digits[8] * 5 // 10) % 10)


def issue(code, used, counters):
    # Allocate within a category in dataset order. Keep existing identifiers reserved.
    while counters[code] < 899 * 9999:
        prefix, serial = divmod(counters[code], 9999)
        counters[code] += 1
        body = f'{101 + prefix:03}{code}{serial + 1:04}'
        if body + check_digit(body) not in used:
            number = body + check_digit(body)
            used.add(number)
            return f'{number[:3]}-{code}-{number[5:]}'
    raise ValueError('가상 사업자등록번호가 소진되었습니다.')


def assign(dataset):
    firms = dataset['companies']
    used = {str(f.get('business_no', '')).replace('-', '') for f in firms}
    counters = defaultdict(int)
    numbers = {}
    changed = False
    for firm in firms:
        cid = firm['id']
        old = firm.get('business_no')
        if not old or old == 'SYN-' + cid:
            code = {'개인': '01', '법인': '81'}.get(firm.get('form'))
            if firm.get('head_office_id'):
                code = '85'
            if code == '81' and (cid, firm.get('name')) in {
                    ('B091', '가온가상군청 (가상)'), ('B100', '솔내가상환경행정청 (가상)')}:
                code = '83'
            if code:
                firm.update(business_no=issue(code, used, counters), business_no_synthetic=True)
                changed = True
            elif old:
                firm['business_no'] = None
                changed = True
        numbers[cid] = firm.get('business_no')
    for row in dataset['sales']:
        cid = row['buyer']
        if cid in numbers and row.get('buyer_business_no') in (None, '', 'SYN-' + cid) and row.get('buyer_business_no') != numbers[cid]:
            row['buyer_business_no'] = numbers[cid]
            changed = True
    return changed


def validate(firms):
    seen = set()
    for firm in firms:
        number = firm.get('business_no')
        if not number:
            continue
        if not isinstance(number, str) or not re.fullmatch(r'(?:[0-9]{10}|[0-9]{3}-[0-9]{2}-[0-9]{5})', number):
            raise ValueError('사업자등록번호는 숫자 10자리 또는 000-00-00000 형식이어야 합니다.')
        digits = number.replace('-', '')
        if check_digit(digits[:9]) != digits[-1] or digits in seen:
            raise ValueError('사업자등록번호 검증번호 또는 중복을 확인하세요.')
        seen.add(digits)
        group = int(digits[3:5])
        if firm.get('form') == '개인' and 81 <= group <= 88 or firm.get('form') == '법인' and not 81 <= group <= 88:
            raise ValueError('기업 형태와 사업자등록번호 구분코드가 일치하지 않습니다.')
