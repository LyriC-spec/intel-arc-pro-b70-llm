"""Aggregate and cross-check published dual-B70 measurements using Python 3."""
import csv
import statistics
from pathlib import Path
from replay import inputs

HERE = Path(__file__).resolve().parent


def write(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def summarize(rows):
    ref = {}
    groups = {}
    for x, *_ in inputs(rows):
        key = x['model'], x['task'], x['target'], x['seed']
        if x['task'] != 'follow':
            identity = (x['input_sha256'], x['prompt'])
            assert ref.setdefault(key, identity) == identity and int(x['cached']) == 0
        else:
            assert ref[x['model'], 'main', x['target'], x['seed']][0] == x['input_sha256']
            assert int(x['cached']) > int(x['target'])-512
        assert int(x['aer_delta']) == 0
        assert 0 < float(x['elapsed_s']) and 0 < float(x['gpu_j'])
        groups.setdefault((x['model'], x['mode'], x['task'], x['target']), []).append(x)
    for (model, mode, task, target), group in groups.items():
        assert sorted(x['seed'] for x in group) == ['41', '42']
        def avg(k):
            return round(statistics.mean(float(x[k]) for x in group), 5)
        def peak(k):
            return max(float(x[k]) for x in group)
        def total(k):
            return sum(int(x[k]) for x in group) if task != 'prose' else ''
        yield dict(model=model, mode=mode, task=task, target=target, n=len(group),
                   prefill_tps=avg('prefill_tps'), decode_tps=avg('decode_tps'),
                   elapsed_s=avg('elapsed_s'), generated=avg('generated'), gpu_j=avg('gpu_j'),
                   rear_mib=peak('rear_mib'), front_mib=peak('front_mib'),
                   correct=total('correct'), out_of=total('out_of'))


if __name__ == '__main__':
    with (HERE/'requests.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    summaries = list(summarize(rows))
    write(HERE/'summary.csv', summaries)
    print(f"{len(rows)} requests, {len(summaries)} pairs")
