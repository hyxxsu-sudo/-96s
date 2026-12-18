"""Synthetic entity identifiers and the five independently invoiced branch fixtures."""
from copy import deepcopy
from datetime import date, timedelta
import hashlib
import hmac
import re

import registration


def birth_prefix(firm):
    if firm.get('form') != '개인':
        return None
    seed = int.from_bytes(hashlib.sha256(firm['id'].encode()).digest()[:4], 'big')
    return (date(1960, 1, 1) + timedelta(days=seed % 12500)).strftime('%y%m%d')


def demo_resident_number(firm, key):
    prefix = birth_prefix(firm)
    raw = hmac.digest(key, ('ccis-demo/' + firm['id']).encode(), 'sha256')
    suffix = str(1 + raw[0] % 2) + f'{int.from_bytes(raw[1:5], "big") % 1000000:06}'
    return prefix + '-' + suffix


def corporate_numbers(firms):
    used = {str(f.get('corporate_no')).replace('-', '') for f in firms}
    serial = 0
    for f in firms:
        if f.get('head_office_id'):
            continue
        old = f.get('corporate_no')
        if f.get('form') != '법인' or (f.get('business_no') or '').replace('-', '')[3:5] == '83':
            if old:
                f['corporate_no'] = None
            continue
        if old and old != 'SYN-CORP-' + f['id']:
            continue
        while True:
            serial += 1
            # A legacy-compatible final digit also fits the current seven-digit serial.
            body = f'110111{serial:06}'
            check = -sum(int(d) * (1 + i % 2) for i, d in enumerate(body)) % 10
            if body + str(check) not in used:
                break
        used.add(body + str(check))
        f['corporate_no'] = body[:6] + '-' + body[6:] + str(check)


def fill_demo_invoice_buyers(dataset):
    """Expand legacy Oxx-xxx placeholders on generated demo invoices."""
    prefixes = ('해든', '미르', '누리', '소담', '한울', '별하', '이음', '다솜', '마루', '여울')
    sectors = ('산업', '전자', '기계', '건축', '금속')
    trades = ('상사', '자재', '유통', '기술', '물류', '부품', '설비', '기획', '개발', '무역')
    profiles = {}
    changed = False
    for sale in dataset['sales']:
        buyer = sale['buyer']
        if sale.get('buyer_business_no') != 'SYN-' + buyer:
            continue
        match = re.fullmatch(r'O(0[1-9]|10)-(0[0-4][0-9]|050)', buyer)
        if not match:
            continue
        owner, serial = map(int, match.groups())
        if not serial or sale['contractor'] != f'C{owner:03}':
            continue
        if buyer not in profiles:
            sector, trade = divmod(serial - 1, len(trades))
            form = '개인' if serial % 3 == 1 else '법인'
            code = '01' if form == '개인' else '81'
            body = f'{700 + owner}{code}{serial:04}'
            number = f'{body[:3]}-{code}-{body[5:]}{registration.check_digit(body)}'
            profile = {'name': prefixes[owner - 1] + sectors[sector] + trades[trade] + ' (가상)',
                       'form': form}
            if form == '개인':
                profile['resident_birth_prefix'] = birth_prefix({'id': buyer, 'form': form})
            else:
                corp = f'110111{700000 + owner * 100 + serial:06}'
                check = -sum(int(d) * (1 + i % 2) for i, d in enumerate(corp)) % 10
                profile['corporate_no'] = corp[:6] + '-' + corp[6:] + str(check)
            profiles[buyer] = profile, number
        profile, number = profiles[buyer]
        sale.setdefault('invoice_buyer', profile)
        sale['buyer_business_no'] = number
        changed = True
    return changed


def validate(firms):
    heads = {f['id']: f for f in firms if not f.get('head_office_id')}
    numbers = set()
    for f in firms:
        number = f.get('corporate_no')
        if number and not re.fullmatch(r'[0-9]{6}-?[0-9]{7}', number):
            raise ValueError('법인등록번호 형식을 확인하세요.')
        if not f.get('head_office_id'):
            if number and number.replace('-', '') in numbers:
                raise ValueError('동일 법인의 지점에는 본점 ID가 필요합니다.')
            if number:
                numbers.add(number.replace('-', ''))
            continue
        head = heads.get(f['head_office_id'])
        if (not head or head['role'] != '구매자' or f['role'] != '구매자'
                or head.get('form') != '법인' or f.get('form') != '법인'
                or (head['deleted'] and not f['deleted']) or not number or head.get('corporate_no') != number
                or f['business_no'].replace('-', '')[3:5] != '85'):
            raise ValueError('본점·지점의 기업 형태, 법인등록번호와 사업장 연결을 확인하세요.')
        if any(f[k] != head[k] for k in ('financials','loans')):
            raise ValueError('지점의 재무·여신은 본점에서 수정하세요.')


def sync_branches(dataset, head):
    for branch in dataset['companies']:
        if branch.get('head_office_id') == head['id']:
            for k in ('corporate_no', 'financials', 'loans'):
                branch[k] = deepcopy(head.get(k))


def add_branches(dataset, *, existing_demo=False):
    firms = dataset['companies']
    by_id = {f['id']: f for f in firms}
    branch_ids = [f'B{i}' for i in range(101, 106)]
    if any(cid in by_id for cid in branch_ids):
        if existing_demo or all(by_id.get(cid, {}).get('head_office_id') for cid in branch_ids):
            return False
        raise ValueError('시연용 지점 ID가 이미 사용 중입니다.')
    candidates = [by_id[r['buyer']] for r in dataset['links'] if r['contractor']=='C010']
    heads = [f for f in candidates if f.get('form')=='법인' and not f['deleted'] and f['loans'] and
             f['financials'] and f.get('ksic') not in ('K','O')][:5]
    if len(heads) < 5:
        if existing_demo:
            return False
        raise ValueError('C010에 연결된 재무·여신 보유 법인 본점이 5곳 필요합니다.')
    for index, (cid, head) in enumerate(zip(branch_ids, heads)):
        branch = deepcopy(head)
        branch.update(id=cid, name=head['name'].replace(' (가상)','')+' '+('동부','서부','남부','북부','중앙')[index]+'지점 (가상)',
                      head_office_id=head['id'], business_no=None)
        firms.append(branch)
        dataset['links'].append(dict(contractor='C010', buyer=cid))
        sales = [s for s in dataset['sales'] if s['contractor']=='C010' and s['buyer']==head['id']]
        for sale in sales:
            supply = max(1, sale['supply']//(4+index))
            vat = supply//10
            dataset['sales'].append({**sale,'buyer':cid,'buyer_business_no':None,'supply':supply,
                                     'vat':vat,'total':supply+vat,'count':max(1,sale['count']//2)})
    registration.assign(dataset)
    return True
