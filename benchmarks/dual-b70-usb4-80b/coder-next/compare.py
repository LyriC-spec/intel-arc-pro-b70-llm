"""Rebuild both models' tables without executing generated code."""
import argparse
import json
from pathlib import Path
import sys
import statistics

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'long-qwen4'))
from verify import read, chat, WARM, follow, build, digest, evaluate, summarize
import csv


def write(name, rows):
    with (HERE/name).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def verify():
    models = ['Coder', '35B']
    tasks = json.loads((HERE/'tasks.json').read_text(encoding='utf-8'))
    plan = json.loads((HERE/'plan.json').read_text(encoding='utf-8'))
    rows = read(HERE/'responses.jsonl')
    programs = read(HERE/'solutions.jsonl')
    scores = read(HERE/'scores.jsonl')
    plain = read(HERE/'unfenced-scores.jsonl')
    assert len(plain)==12
    assert len(rows) == 16 and len(programs) == len(scores) == 12
    fields, table, coding = [], [], []
    for model in models:
        rr = [r for r in rows if r['model'] == model]
        assert [{k:r[k] for k in p} for r,p in zip(rr,plan)] == plan and len(rr)==len(plan)==8
        details = []
        for r in rr:
            assert r['cached'] == 0 and r['follow_cached'] >= r['prompt'] - 12
            assert 0 < r['text_tokens'] <= r['prompt']
            assert r['prompt'] + r['generated'] < 262144
            assert r['follow_cached'] + r['follow_prompt'] + r['follow_generated'] < 262144
            assert min(r['prefill_tps'], r['decode_tps'], r['elapsed_s'], r['follow_s']) > 0
            details.extend(dict(model=model, **x) for x in evaluate(r))
        fields.extend(details)
        table.extend(dict(model=model, **x) for x in summarize(rr, details))
        for task, prompt in tasks.items():
            a, = [r for r in programs if (r['label'],r['part']) == (model,task)]
            s, = [r for r in scores if (r['model'],r['task']) == (model,task)]
            u, = [r for r in plain if (r['model'],r['task']) == (model,task)]
            assert u['total']==s['total'] and 0<=u['passed']<=u['total']
            assert a['sha256'] == digest(prompt) and a['cached'] == 0
            assert s['total'] == (5 if task=='sql' else 8) and 0 <= s['passed'] <= s['total']
            if 'checks' in s:
                assert len(s['checks'])==8 and sum(s['checks']) == s['passed']
            coding.append(dict(model=model, task=task, passed=s['passed'], cases=s['total'],
                               solved=int(s['passed']==s['total']), unfenced_passed=u['passed'],
                               unfenced_solved=int(u['passed']==u['total']), finish=a['finish'],
                               prompt=a['prompt'], generated=a['generated'], elapsed_s=a['elapsed_s'],
                               decode_tps=a['decode_tps'], answer_sha256=digest(a['answer'])))
        group = [r for r in coding if r['model']==model]
        assert sum(r['cases'] for r in group)==45
        print(model, sum(r['solved'] for r in group), 'tasks,', sum(r['passed'] for r in group),
              'cases, seconds', round(sum(r['elapsed_s'] for r in group), 2),
              'mean decode', round(statistics.mean(r['decode_tps'] for r in group), 2))
    write('fields.csv', fields)
    write('summary.csv', table)
    write('coding.csv', coding)


def repeat():
    print(json.dumps(chat([dict(role='user', content=WARM)], 42, 160)), flush=True)
    for name,prompt in json.loads((HERE/'tasks.json').read_text(encoding='utf-8')).items():
        print(json.dumps(dict(task=name, result=chat([dict(role='user', content=prompt)],41,2048))), flush=True)
    for p in json.loads((HERE/'plan.json').read_text(encoding='utf-8')):
        seed = p['seed']
        text, _, _, name = build(p['rows'], seed)
        assert digest(text) == p['input_sha256']
        messages = [dict(role='user', content=text)]
        a = chat(messages, seed, 384)
        b = chat(follow(messages, a['answer'], name), seed, 512, True)
        print(json.dumps(dict(**p, main=a, follow=b)), flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeat', action='store_true', help='send the prompts to localhost')
    args = parser.parse_args()
    repeat() if args.repeat else verify()
