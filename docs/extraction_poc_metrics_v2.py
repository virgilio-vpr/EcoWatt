"""Reference-only scoring and resource summaries for the isolated 13.2 experiment."""

from collections import Counter
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math
import re

from extraction_poc_contract import ITEM_SCHEMA, normalized_label

HEADERS = ('reference_month', 'consumer_unit', 'subgroup', 'tariff_modality', 'total_paid')
ITEM_FIELDS = tuple(key for key in ITEM_SCHEMA['properties'] if key != 'source_label')
SCALES = {'total_paid': 2, 'quantity': 3, 'unit_price_taxed': 5, 'tariff_rate': 5,
          'amount': 2, 'pis_cofins_amount': 2, 'icms_base': 2, 'icms_rate': 4, 'icms_amount': 2}
MISSING = object()


def value_equal(field, expected, observed):
    if observed is MISSING or type(expected) is not type(observed):
        return False
    if field in SCALES and type(expected) is str:
        if not re.fullmatch(r'-?(?:0|[1-9][0-9]*)\.[0-9]+', observed) or len(observed) > 40:
            return False
        try:
            unit = Decimal(1).scaleb(-SCALES[field])
            return Decimal(expected).quantize(unit, rounding=ROUND_HALF_UP) == Decimal(observed).quantize(unit, rounding=ROUND_HALF_UP)
        except InvalidOperation:
            return False
    return expected == observed


def fields(row):
    if not isinstance(row, dict):
        return {}
    result = {key: row.get(key, MISSING) for key in ITEM_FIELDS}
    if row.get('item_type') == 'other_charge':
        label = row.get('source_label')
        label = normalized_label(label) if isinstance(label, str) else MISSING
        result['other_label'] = 'DIC' if isinstance(label, str) and label.startswith('DIC ') else label
    return result


def assignment(costs):
    """Minimum-cost one-to-one alignment (square Hungarian algorithm, deterministic ties)."""
    n = len(costs)
    if not n:
        return []
    u, v, p, way = [0]*(n+1), [0]*(n+1), [0]*(n+1), [0]*(n+1)
    for i in range(1, n+1):
        p[0] = i
        j0, minv, used = 0, [math.inf]*(n+1), [False]*(n+1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], math.inf, 0
            for j in range(1, n+1):
                if not used[j]:
                    cur = costs[i0-1][j-1]-u[i0]-v[j]
                    if cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(n+1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    return sorted((p[j]-1, j-1) for j in range(1, n+1))


def score_observation(reference, observed):
    """Score even rejected/partial responses; never feed alignment back to extraction."""
    reference = reference or {}
    observed = observed if isinstance(observed, dict) else {}
    expected_rows = reference.get('items', [])
    actual_rows = observed.get('items', [])
    actual_rows = actual_rows if isinstance(actual_rows, list) else []
    # Bound hostile model output before the cubic alignment. Overflow cannot be exact.
    overflow = max(0, len(actual_rows)-120)
    actual_rows = actual_rows[:120]
    n = max(len(expected_rows), len(actual_rows))
    expected_fields, actual_fields = list(map(fields, expected_rows)), list(map(fields, actual_rows))
    costs = []
    for i in range(n):
        costs.append([])
        for j in range(n):
            if i >= len(expected_rows) or j >= len(actual_rows):
                cost = 100
            else:
                left, right = expected_fields[i], actual_fields[j]
                # Align by the best field agreement; all errors remain scored afterwards.
                cost = sum(not value_equal(key, val, right.get(key, MISSING)) for key, val in left.items())
            costs[-1].append(cost)
    matches = dict(assignment(costs))
    checks, extras, exact_items = [], [], 0

    def check(path, field, expected, actual):
        checks.append({'path': path, 'field': field, 'expected': expected,
                       'observed': None if actual is MISSING else actual,
                       'observed_present': actual is not MISSING,
                       'exact': value_equal(field, expected, actual)})

    for key in HEADERS:
        if key in reference:
            check(key, key, reference[key], observed.get(key, MISSING))
    for i, left in enumerate(expected_fields):
        j = matches.get(i, n)
        right = actual_fields[j] if j < len(actual_fields) else {}
        before = len(checks)
        for key, val in left.items():
            check(f'items/{i}/{key}', key, val, right.get(key, MISSING))
        row_extras = []
        if j < len(actual_rows):
            row = actual_rows[j]
            row_extras = sorted(set(row)-set(ITEM_SCHEMA['properties'])) if isinstance(row, dict) else ['invalid_item']
            row_extras += sorted(set(right)-set(left))
            extras.extend(f'items/{j}/{key}' for key in row_extras)
        if j < len(actual_rows) and all(row['exact'] for row in checks[before:]) and not row_extras:
            exact_items += 1
    paired = {j for i, j in matches.items() if i < len(expected_rows) and j < len(actual_rows)}
    unmatched = [j for j in range(len(actual_rows)) if j not in paired]
    extras.extend(f'items/{j}' for j in unmatched)
    extras.extend(sorted(set(observed)-set(HEADERS)-{'items', 'warnings'}))
    by_field = {}
    for row in checks:
        entry = by_field.setdefault(row['field'], {'expected': 0, 'exact': 0})
        entry['expected'] += 1
        entry['exact'] += int(row['exact'])
    return {'expected_fields': len(checks), 'exact_fields': sum(row['exact'] for row in checks),
            'by_field': by_field, 'checks': checks, 'extra_fields_or_items': extras,
            'expected_items': len(expected_rows), 'observed_items': len(actual_rows)+overflow,
            'exact_items': exact_items, 'unmatched_observed_items': len(unmatched)+overflow,
            'item_recall': ratio(exact_items, len(expected_rows)),
            'item_precision': ratio(exact_items, len(actual_rows)+overflow),
            'exact_match': bool(reference) and all(row['exact'] for row in checks) and not extras and not overflow,
            'alignment': 'maximum_field_agreement_one_to_one_v2', 'observation_truncated_items': overflow}


def ratio(numerator, denominator):
    return format(Decimal(numerator)/Decimal(denominator), '.6f') if denominator else None


def distribution(values):
    values = sorted(values)
    n = len(values)
    return {'n': n, 'median': ((values[(n-1)//2]+values[n//2])/2) if n else None,
            'p95_nearest_rank': values[math.ceil(Decimal('0.95')*n)-1] if n else None,
            'maximum': values[-1] if n else None}


def aggregate(rows):
    """Keep generation/development out of evaluation denominators; retain failures."""
    result = {}
    for arm in sorted({row['arm'] for row in rows}):
        evaluation = [row for row in rows if row['arm'] == arm and row['split'] == 'evaluation']
        strata = {'all': evaluation}
        for dimension in ('format', 'modality', 'condition'):
            for value in sorted({row[dimension] for row in evaluation}):
                strata[f'{dimension}/{value}'] = [row for row in evaluation if row[dimension] == value]
        output = {}
        for key, selected in strata.items():
            output[key] = {'documents': len(selected), 'accepted_exact': sum(row['accepted'] and row['postvalidation']['exact_match'] for row in selected),
                           'prevalidation_expected_fields': sum(row['prevalidation']['expected_fields'] for row in selected),
                           'prevalidation_exact_fields': sum(row['prevalidation']['exact_fields'] for row in selected),
                           'prevalidation_by_field': {}, 'latency_ms': distribution([row['wall_ms'] for row in selected])}
            for row in selected:
                for field, counts in row['prevalidation']['by_field'].items():
                    target = output[key]['prevalidation_by_field'].setdefault(field, Counter())
                    target.update(counts)
        result[arm] = output
    return result


def cost_comparison(integral, adaptive):
    if integral is None or adaptive is None or Decimal(integral) <= 0:
        return {'status': 'inconclusive', 'adaptive_to_full_ratio': None}
    return {'status': 'comparable', 'adaptive_to_full_ratio': format(Decimal(adaptive)/Decimal(integral), '.6f')}
