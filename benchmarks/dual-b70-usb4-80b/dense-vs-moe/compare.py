"""Check paired inputs offline, or repeat the exact journals on one server."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'revision-test'))
from check import evaluate, repeat, summarize

REF = HERE.parent / 'revision-test' / 'responses.jsonl'
REF_HASH = '1d34a2b5fb704053abef49500719831587595abbfdd6907599e6833c76247204'


def read(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def key(row):
    return row['target'], row['seed']


def paired(ref, rows, control=False):
    reference = {key(r): r for r in ref}
    assert len(reference) == len(ref) == (6 if control else 30)
    assert len(rows) == len(ref) and {key(r) for r in rows} == set(reference)
    for r in rows:
        other = reference[key(r)]
        assert all(r[k] == other[k] for k in ('rows', 'input_sha256'))
        assert r['cached'] == 0 and r['follow_cached'] >= r['prompt'] - 12
        assert 0 < r['prompt'] < 262144
        assert r['elapsed_s'] > 0 and r['generated'] > 0 and r['decode_tps'] > 0


def compare(model, ref, rows, control=False):
    paired(ref, rows, control)
    details = [v for r in rows for v in evaluate(r)]
    output = []
    for summary in summarize(rows, details):
        target = summary['target']
        records = [x for x in details if x['target'] == target and x['task'] == 'main']
        updates = [x for x in records if x['previous']]
        others = [x for x in records if not x['previous']]
        assert len(updates) == 4 * summary['journals']
        n_ok = sum(x['result'] == 'correct' for x in others)
        assert n_ok + summary['current'] == summary['correct']
        output.append(dict(model=model, **summary, controls_correct=n_ok, controls=len(others)))
    return output, details


def save(name, rows):
    import csv
    with (HERE/name).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def main():
    if not __debug__:
        raise RuntimeError('Run without -O so validation is enabled')
    if hashlib.sha256(REF.read_bytes()).hexdigest() != REF_HASH:
        raise ValueError('The reference file has changed. Check the repository revision and LF endings.')
    ref = read(REF)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeat', type=int, choices=sorted({r['target'] for r in ref}),
                        help='send one target length to the running server on localhost:18886')
    parser.add_argument('--control', action='store_true', help='with --repeat, use the longer control journals')
    args = parser.parse_args()
    if args.repeat:
        source = read(HERE / '27B-control.jsonl') if args.control else ref
        selected = [r for r in source if r['target'] == args.repeat]
        if not selected:
            parser.error('Control targets are 131072 and 240000')
        repeat(selected)
        return
    summary = []
    for model in ('27B', '35B', '80B'):
        rows = ref if model == '80B' else read(HERE / f'{model}.jsonl')
        table, details = compare(model, ref, rows)
        summary.extend(table)
        save(f'{model}-fields.csv', details)
        print(model, len(rows), 'journals,', len(details), 'answers including follow-ups')
    save('summary.csv', sorted(summary, key=lambda x: (x['target'], x['model'])))
    controls = []
    matched = read(HERE/'27B-control.jsonl')
    for model in ('27B', '35B'):
        rows = read(HERE/f'{model}-control.jsonl')
        table, details = compare(model, matched, rows, control=True)
        for r in rows:
            assert r['target'] in (131072, 240000)
            assert abs(r['target'] - r['prompt']) < 512
            original = next(o for o in ref if key(o) == key(r))
            assert original['rows'] < r['rows']
            for a,b in zip(evaluate(original), evaluate(r)):
                assert all(a[k] == b[k] for k in ('place','previous','expected','task'))
        save(f'{model}-control-fields.csv', details)
        controls.extend(table)
    save('control.csv', sorted(controls, key=lambda x: (x['target'], x['model'])))


if __name__ == '__main__':
    main()
