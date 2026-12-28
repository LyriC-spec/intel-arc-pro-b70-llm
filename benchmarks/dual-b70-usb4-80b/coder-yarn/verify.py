"""Validate the stored code tests offline or repeat a target on localhost."""
import argparse
import csv
import json
from pathlib import Path
import sys
import time
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'revision-test'))
from check import evaluate, summarize, follow
from journal import build
from replay import digest, WARM

REFERENCE = HERE.parent / 'dense-vs-moe' / '35B-control.jsonl'
TARGETS = (524288, 1000000)


def read(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def write(name, rows):
    with (HERE/name).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def chat(messages, seed, limit, cached=False):
    data = dict(model='bench', messages=messages, temperature=0.0, top_p=.95,
                top_k=64, min_p=0.0, seed=seed, cache_prompt=cached,
                max_tokens=limit, stream=False)
    req = urllib.request.Request(
        'http://127.0.0.1:18886/v1/chat/completions',
        json.dumps(data, ensure_ascii=False).encode(), {'Content-Type': 'application/json'})
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=16500) as response:
        result = json.load(response)
    choice = result['choices'][0]
    if choice['finish_reason'] != 'stop':
        raise ValueError('Incomplete response')
    return dict(elapsed_s=round(time.monotonic()-start, 4),
                answer=choice['message'].get('content') or '', timings=result['timings'])


def repeat(rows):
    print(json.dumps(chat([dict(role='user', content=WARM)], 42, 160)), flush=True)
    for r in rows:
        seed = r['seed']
        text, _, _, name = build(r['rows'], seed)
        if digest(text) != r['input_sha256']:
            raise ValueError('Input hash mismatch')
        messages = [dict(role='user', content=text)]
        a = chat(messages, seed, 384)
        b = chat(follow(messages, a['answer'], name), seed, 512, True)
        result = dict(r, answer=a['answer'], follow_answer=b['answer'])
        fields = evaluate(result)
        print(json.dumps(dict(target=r['target'], seed=seed, main=a, follow=b,
                              fields=fields), ensure_ascii=False), flush=True)


def validate(rows):
    assert sorted((r['target'], r['seed']) for r in rows) == [
        (target, seed) for target in TARGETS for seed in (41, 42)]
    refs = {r['seed']: evaluate(r) for r in read(REFERENCE) if r['target'] == 240000}
    details = []
    for r in rows:
        assert r['target'] <= r['text_tokens'] <= r['target'] + 130
        assert r['text_tokens'] <= r['prompt'] < r['target'] + 256
        assert r['cached'] == 0 and r['follow_cached'] >= r['prompt'] - 12
        assert r['prompt'] + r['generated'] < 1015808
        assert r['follow_cached'] + r['follow_prompt'] + r['follow_generated'] < 1015808
        assert min(r['prefill_tps'], r['decode_tps'], r['elapsed_s'], r['follow_s']) > 0
        fields = evaluate(r)
        assert len(fields) == len(refs[r['seed']]) == 15
        for now, before in zip(fields, refs[r['seed']]):
            assert all(now[k] == before[k] for k in ('place','previous','expected','task'))
        details.extend(fields)
    table = list(summarize(rows, details))
    for group in table:
        matching = [r for r in rows if r['target'] == group['target']]
        for metric in ('rear_mib', 'front_mib', 'gpu_c', 'memory_c'):
            group['max_' + metric] = max(r[metric] for r in matching)
    return details, table


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O so validation is enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeat', type=int, choices=TARGETS,
                        help='send both journals and their follow-ups to the local server')
    parser.add_argument('--seed', type=int, choices=(41, 42), help='repeat only one seed')
    args = parser.parse_args()
    rows = read(HERE / 'responses.jsonl')
    details, table = validate(rows)
    if args.repeat:
        repeat([r for r in rows if r['target'] == args.repeat and args.seed in (None, r['seed'])])
    else:
        write('fields.csv', details)
        write('summary.csv', table)
        print('Checked four journals with 56 fields and four follow-ups.')
