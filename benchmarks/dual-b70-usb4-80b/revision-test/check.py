"""Verify the synthetic answers offline or repeat a length on a running local server."""
import argparse
import csv
import json
from pathlib import Path
import re
import statistics
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from journal import build, score
from replay import digest, chat, WARM


def write(name, rows):
    with (HERE/name).open('w', newline='', encoding='utf-8') as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def question(name):
    return f'Wie lautet der letzte Schrankcode für {name}? Antworte nur mit den sechs Ziffern.'


def follow(messages, answer, name):
    return messages + [dict(role='assistant', content=answer),
                       dict(role='user', content=question(name))]


def repeat(rows):
    print(json.dumps(chat([dict(role='user', content=WARM)], 42, 160)))
    for r in rows:
        seed = r['seed']
        text, expected, old, name = build(r['rows'], seed)
        if digest(text) != r['input_sha256']:
            raise ValueError('Journal hash mismatch')
        messages = [dict(role='user', content=text)]
        a = chat(messages, seed, 384)
        b = chat(follow(messages, a['answer'], name), seed, 512, True)
        print(json.dumps(dict(target=r['target'], seed=seed, main=a, follow=b,
                              score=score(a['answer'], expected, old),
                              expected_follow=expected[name]), ensure_ascii=False), flush=True)


def evaluate(r):
    text, expected, old, name = build(r['rows'], r['seed'])
    assert digest(text) == r['input_sha256']
    assert len(old) == 4 and len(expected) == 14 and name in old
    # Verify both the codes and their order directly in the generated text.
    for place, code in expected.items():
        seen = re.findall(r'Schrankregister \| Standort '+re.escape(place)+
                          r' \| gültiger Schrankcode (\d{6})\.', text)
        assert seen == ([old[place], code] if place in old else [] if code == 'FEHLT' else [code])
    result = []
    for task, answer in [('main', r['answer']), ('follow', r['follow_answer'])]:
        for place in expected if task == 'main' else [name]:
            if task == 'main':
                found = re.findall(r'(?im)\b'+re.escape(place)+r'\b[^\n\d]{0,20}?(\b\d{6}\b|\bFEHLT\b)', answer)
            else:
                found = re.findall(r'\b\d{6}\b', answer)
            got = found[0].upper() if len(found) == 1 else 'UNPARSED'
            tag = 'correct' if got == expected[place] else 'old' if got == old.get(place) else 'other'
            result.append(dict(target=r['target'], seed=r['seed'], task=task, place=place,
                               previous=old.get(place, ''), expected=expected[place], returned=got, result=tag))
    reference = score(r['answer'], expected, old)
    assert sum(x['result']=='correct' for x in result[:-1]) == reference['correct']
    assert sum(x['result']=='old' for x in result[:-1]) == reference['stale']
    return result


def summarize(rows, details):
    def total(group, label):
        return sum(x['result'] == label for x in group)

    for target in sorted({r['target'] for r in rows}):
        rr = [r for r in rows if r['target'] == target]
        pp = [r['prompt'] for r in rr]
        fields = [x for x in details if x['target'] == target and x['task'] == 'main']
        updates = [x for x in fields if x['previous']]
        replies = [x for x in details if x['target'] == target and x['task'] == 'follow']
        assert len(updates) == 4*len(rr) and len(fields) == 14*len(rr)
        assert len(replies) == len(rr)
        def avg(key):
            return round(statistics.mean(r[key] for r in rr), 4)
        yield dict(target=target, min_prompt=min(pp), max_prompt=max(pp), journals=len(rr),
                   fields=len(fields), correct=total(fields,'correct'), updates=len(updates),
                   current=total(updates,'correct'), stale=total(updates,'old'), other=total(updates,'other'),
                   journals_with_stale=len({f['seed'] for f in updates if f['result']=='old'}),
                   follow_correct=total(replies,'correct'), follow_stale=total(replies,'old'),
                   prefill_tps=avg('prefill_tps'), decode_tps=avg('decode_tps'),
                   elapsed_s=avg('elapsed_s'), follow_s=avg('follow_s'))


def verify(rows):
    assert len({(r['target'],r['seed']) for r in rows}) == len(rows)
    details = []
    for r in rows:
        assert abs(r['target'] - r['prompt']) < 256 and r['cached'] == 0
        assert r['follow_cached'] >= r['prompt']-8
        details.extend(evaluate(r))
    with (HERE.parent/'long-answers.csv').open(encoding='utf-8') as f:
        original = list(csv.DictReader(f))
    previous = [{k:str(v) for k,v in row.items() if k != 'target'}
                for row in details if row['target'] == 240000]
    if previous:
        assert previous == original
    result = list(summarize(rows, details))
    write('fields.csv', details)
    write('summary.csv', result)
    print(f'Checked {len(rows)} journals and {len(rows)} follow-ups.')


if __name__ == '__main__':
    data = [json.loads(line) for line in (HERE/'responses.jsonl').read_text(encoding='utf-8').splitlines()]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeat', type=int, choices=sorted({x['target'] for x in data}),
                        help='send one target length to llama-server on local port 18886')
    options = parser.parse_args()
    if options.repeat is None:
        verify(data)
    else:
        repeat([x for x in data if x['target'] == options.repeat])
