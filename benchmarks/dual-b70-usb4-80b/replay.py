"""Run beside the configured llama-server or verify the published inputs offline."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.request

from journal import build, score

HERE = Path(__file__).resolve().parent
PROSE = 'Erkläre einem neuen Administrator in etwa 400 Wörtern, wie sich ein Backup von einem lokalen Snapshot unterscheidet. Nenne zwei Fehler bei der Wiederherstellung und schließe mit einem konkreten Testplan.'
WARM = 'Wie viel ist 17 plus 8? Antworte nur mit der Zahl.'


def digest(body):
    return hashlib.sha256(body.encode('utf-8')).hexdigest()


def chat(messages, seed, limit, follow=False):
    data = dict(model='bench', messages=messages, temperature=0.0, top_p=.95,
                top_k=64, min_p=0.0, seed=seed, cache_prompt=follow,
                max_tokens=limit, stream=False)
    req = urllib.request.Request(
        'http://127.0.0.1:18886/v1/chat/completions',
        json.dumps(data, ensure_ascii=False).encode(), {'Content-Type': 'application/json'})
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=1800) as response:
        result = json.load(response)
    choice = result['choices'][0]
    return dict(elapsed_s=round(time.monotonic()-start, 4), finish=choice['finish_reason'],
                answer=choice['message'].get('content') or '', timings=result['timings'])


def inputs(rows):
    for x in rows:
        part, seed = x['task'], int(x['seed'])
        if part == 'prose':
            body, expected, old, name = PROSE, {}, {}, ''
        else:
            body, expected, old, name = build(int(x['rows']), seed)
        if digest(body) != x['input_sha256']:
            raise ValueError(f"Bad input hash {x['mode']} {part} {seed}")
        yield x, body, expected, old, name


def replay(rows):
    print(json.dumps(chat([dict(role='user', content=WARM)], 42, 160)))
    for x, body, expected, old, name in inputs(rows):
        seed = int(x['seed'])
        if x['task'] == 'follow':
            question = f'Wie lautet der letzte Schrankcode für {name}? Antworte nur mit den sechs Ziffern.'
            messages += [dict(role='assistant', content=answer), dict(role='user', content=question)]
            r = chat(messages, seed, 512, True)
            r['correct'] = int(re.findall(r'\b\d{6}\b', r['answer']) == [expected[name]])
        else:
            messages = [dict(role='user', content=body)]
            r = chat(messages, seed, 256 if x['task']=='prose' else 384)
            answer = r['answer']
            if expected:
                r.update(score(answer, expected, old))
        print(json.dumps(dict(mode=x['mode'], task=x['task'], seed=seed, **r),
                         ensure_ascii=False), flush=True)


if __name__ == '__main__':
    with (HERE/'requests.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--verify-only', action='store_true')
    action.add_argument('--mode', choices=sorted({x['mode'] for x in rows}))
    args = parser.parse_args()
    if args.verify_only:
        print(f'Verified {len(list(inputs(rows)))} input hashes including base journals for follow-ups.')
    else:
        replay([x for x in rows if x['mode'] == args.mode])
