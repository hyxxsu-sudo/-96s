"""Published KSIC peer comparisons. Values use percent, including interest coverage."""
import json
from pathlib import Path

import ksic

EDITIONS = json.loads(Path(__file__).with_name('bok_industries.json').read_text(encoding='utf-8'))


def company_metrics(current, previous):
    def percent(numerator, denominator):
        if numerator is None or denominator is None or denominator <= 0:
            return None
        return 100 * numerator / denominator

    def growth(key):
        value = percent(current.get(key), previous.get(key))
        return None if value is None else value - 100

    return dict(revenue_growth=growth('revenue'), asset_growth=growth('assets'),
                ppe_growth=growth('ppe'), operating_margin=percent(current.get('operating_profit'), current.get('revenue')),
                net_margin=percent(current.get('net_income'), current.get('revenue')),
                interest_coverage=percent(current.get('operating_profit'), current.get('interest')),
                debt_equity=percent(current.get('liabilities'), current.get('equity')),
                borrowings_assets=percent(current.get('borrowings'), current.get('assets')))


def comparisons(firm, as_of):
    if firm.get('form') != '법인':
        return []
    section = firm.get('ksic')
    if section not in ksic.SECTION_INDUSTRIES or firm['industry'] != ksic.SECTION_INDUSTRIES[section]:
        return []
    records = {row['year']: row for row in firm['financials'] if row['available'] <= as_of}
    results = []
    for year in sorted(records, reverse=True):
        edition = EDITIONS.get(str(year))
        if not edition or edition['published'] > as_of:
            continue
        ref = edition['sections'].get(section)
        # BOK omits research and development (M70) from its M aggregate.
        if not ref or (section == 'M' and firm.get('ksic_division') not in ('71', '72', '73')):
            continue
        current = records[year]
        if year == 2024 and (current.get('assets') in (0, None) or current.get('revenue') in (0, None)):
            continue
        values = company_metrics(current, records.get(year - 1, {}))
        metrics = []
        for metric, reference in ref['values'].items():
            row = dict(metric=metric, company=values[metric])
            if year == 2024:
                row.update(q25=reference[0], q50=reference[1], q75=reference[2])
            else:
                row['aggregate'] = reference
            metrics.append(row)
        results.append(dict(year=year, published=edition['published'], source=edition['source'],
                            pdf_page=ref['pdf_page'], section=section, unit='percent',
                            kind='quartiles' if year == 2024 else 'aggregate', metrics=metrics))
    return results


def apply_margin_scenario(dataset):
    """Use published 2024 peer margins for the next year's synthetic accounts only."""
    import random
    edition = EDITIONS['2024']
    rng = random.Random(dataset['seed'] + 2024)
    matched = 0
    for firm in dataset['companies']:
        if firm.get('head_office_id'):
            continue
        section = firm.get('ksic')
        ref = edition['sections'].get(section)
        if not ref or firm.get('form') != '법인':
            continue
        if section == 'M' and firm.get('ksic_division') not in ('71', '72', '73'):
            continue
        for statement in firm['financials']:
            if statement['year'] != 2025 or statement['available'] < edition['published']:
                continue
            q25, q50, q75 = ref['values']['operating_margin']
            position = rng.uniform(-1, 1)
            margin = q50 + position * ((q50 - q25) if position < 0 else (q75 - q50))
            old_profit = statement['operating_profit']
            profit = round(statement['revenue'] * margin / 100)
            cash_factor = statement['cfo'] / old_profit if old_profit else 1
            statement['operating_profit'] = profit
            statement['sga'] = statement['gross_profit'] - profit
            pretax = profit + statement['interest_income'] - statement['interest'] + statement['other_nonoperating']
            statement['pretax_income'] = pretax
            statement['net_income'] = pretax - statement['tax']
            statement['cfo'] = round(profit * cash_factor)
            statement['cff'] = statement['cash_change'] - statement['cfo'] - statement['cfi']
            matched += 1
    import entities
    for head in dataset['companies']:
        if not head.get('head_office_id'):
            entities.sync_branches(dataset, head)
    if matched == 0:
        raise ValueError('2025년 결산·입수 완료 재무와 비교 가능한 법인기업이 필요합니다.')
    dataset['generation_method'] = 'bok2024_margin'
    return matched
