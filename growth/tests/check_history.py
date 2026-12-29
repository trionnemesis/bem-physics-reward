"""Replay difficult examples and test that future load changes leave the past intact.

Run 'make build/deploy build/reference' first, then
    python3 tests/check_history.py --reference

Post-study software regression, not a blind statistical experiment. Select cases
using previously saved results. Give the C++ agent only the input schedule and
the frozen policy. Every output is written under a temporary directory.
"""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from verify import check, read, same, value

REPORT = ROOT / 'report'
SETS = [(REPORT, ROOT / 'data/test.csv'), (REPORT / 'repeat', REPORT / 'repeat/test.csv')]
MODEL = REPORT / 'model/policy.txt'


def choose():
    # Unchanged straight example, appendix example, largest missed local error.
    missed = max((r for r in read(REPORT / 'audit/steps.csv') if r['used'] == '0'),
                 key=lambda r: value(r, 'proposal_error_mm'))
    ids = {'S-732903-0001F', 'Z-732903-0004A', missed['id']}
    pool = []
    for folder, cases in SETS:
        stats = read(folder / 'eval/agent/paths.csv')
        for field in ('H', 'max_mm', 'end_pct', 'angle_mae_deg', 'step_mape_pct'):
            ids.add(max(stats, key=lambda r: value(r, field))['id'])
        pool.extend(read(cases))
    selected = [r for r in pool if r['id'] in ids]
    check(len(selected) == len(ids) == 10, 'selection changed')
    return selected


def simulate(tmp, label, specs, reference=False):
    path = tmp / (label + '.csv')
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(specs[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(specs)
    out = tmp / label
    if reference:
        command = [ROOT / 'build/reference', 'reference', path, out]
    else:
        command = [ROOT / 'build/deploy', 'agent', path, out, MODEL]
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
               BLIS_NUM_THREADS='1')
    env.setdefault('OMP_NUM_THREADS', '4')
    subprocess.run(command, check=True, cwd=tmp, env=env)
    rows = read(out / 'steps.csv')
    result = {(r['id'], int(r['step'])): r for r in rows}
    check(len(result) == len(rows) == len(specs) * 16, label)
    return result


def compare(data, archive):
    # Numeric replay across platforms can differ at floating-point roundoff.
    expected = {}
    for folder, _ in SETS:
        for row in read(folder / archive / 'steps.csv'):
            key = row['id'], int(row['step'])
            if key in data:
                expected[key] = row
    check(expected.keys() == data.keys(), 'replay coverage')
    exact = 0
    for key, row in data.items():
        old = expected[key]
        exact += int(row == old)
        for field in ('cycles', 'refine', 'H', 'L', 'M', 'P', 'D', 'guard'):
            check(row[field] == old[field], (key, field, row[field], old[field]))
        for field in ('x_mm', 'y_mm', 'angle_deg', 'turn_deg', 'step_mm', 'dKI', 'dKII'):
            same(value(row, field), value(old, field), tol=1e-8)
    print(f'{archive}: {len(data)} steps matched. Entire rows identical: {exact}.')


def test(run_reference):
    specs = choose()
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        orig = simulate(tmp, 'original', specs)
        compare(orig, 'blind/agent')
        # Reorder the cases and change their arbitrary names. Keep these same
        # new names and order for both the control and the changed schedule.
        control = [dict(r, id=f'CASE-{i:04}R') for i, r in enumerate(specs)]
        changed = [r.copy() for r in control]
        for row in changed:
            for j in range(9, 17):
                field = f'tau_ratio_{j}'
                row[field] = str(-value(row, field))
        renamed = simulate(tmp, 'renamed', control[::-1])
        alt = simulate(tmp, 'changed', changed[::-1])
        for plate, variant in zip(specs, control):
            a, b = plate['id'], variant['id']
            for j in range(1, 17):
                check(dict(orig[a, j], id=b) == renamed[b, j], ('name/order', a, j))
                if j <= 8:
                    check(renamed[b, j] == alt[b, j], ('future load changed prefix', a, j))
                if j == 9:
                    x, y = renamed[b, j], alt[b, j]
                    check(value(x, 'tau_ratio') == -value(y, 'tau_ratio'), a)
                    check(abs(value(x, 'angle_deg') - value(y, 'angle_deg')) > 1e-6, a)
        if run_reference:
            compare(simulate(tmp, 'reference', specs, reference=True), 'truth/reference')
    print('PASS: case order and labels left all 160 steps unchanged. Reversing shear '
          'after step 8 left the first 80 unchanged and altered all ten step-9 headings.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', action='store_true', help='also replay 160 fine steps')
    test(parser.parse_args().reference)
