"""Rebuild tables from stored grades without executing model code."""
import ast
import csv
from grade import extract
import json
from pathlib import Path
from statistics import mean
from project import *

HERE=Path(__file__).resolve().parent
MODELS=['27B','35B','Next','Coder']


def read(f):
    return [json.loads(x) for x in (HERE/f).read_text(encoding='utf-8').splitlines()]


def write(name,rows):
    with (HERE/name).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f, fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def verify():
    plan={(p['target'],p['seed']):p for p in json.loads((HERE/'plan.json').read_text())}
    grades=read('scores.jsonl')
    answers=read('responses.jsonl')
    assert len(answers)==len(grades)==96
    details=[]
    summary=[]
    for model in MODELS:
        for t in TARGETS:
            group=[]
            for seed in SEEDS:
                p=plan[t,seed]
                def match(r):
                    return (r['label'],r['target'],r['seed'])==(model,t,seed)
                a,=filter(match,answers)
                g,=filter(match,grades)
                assert a['sha256']==p['input_sha256']==digest(history(p['rows'],seed))
                assert a['cached']==0 and a['prompt']+a['generated']<262144
                assert 0<a['text_n']<=a['prompt'] and abs(a['prompt']-t)<max(512,t*.05)
                assert a['finish'] in ('stop','length') and min(a['elapsed'],a['decode_tps'],a['prefill_tps'])>0
                assert len(g['checks'])==6 and all(type(x)==bool for x in g['checks'])
                assert len(g['integrated'])==6 and all(type(x)==bool for x in g['integrated'])
                # Some replies also reproduced the old example. Score identifiers
                # only in the requested function, and keep whole-reply grades separately.
                src,fenced=extract(a['answer'])
                assert fenced==g['fenced']
                funcs=[x for x in ast.parse(src).body if isinstance(x,ast.FunctionDef)]
                fn,=[x for x in funcs if x.name==('total' if seed<43 else 'peak')]
                tokens=set()
                for n in ast.walk(fn):
                    if isinstance(n,ast.Constant) and isinstance(n.value,str):tokens.add(n.value)
                    if isinstance(n,ast.Name):tokens.add(n.id)
                    if isinstance(n,ast.Attribute):tokens.add(n.attr)
                    if isinstance(n,ast.keyword):tokens.add(n.arg)
                names=[('both' if b in tokens else 'old') if o in tokens else
                       ('current' if b in tokens else 'absent') for o,b in zip(*spec(seed))]
                if len(funcs)==1: assert names==g['names']
                assert len(names)==4 and set(names)<={'old','current','absent','both','unknown'}
                solved=int(all(g['checks']) and a['finish']=='stop')
                assert (g['status']=='pass')==all(g['checks'])
                group.append(dict(model=model,target=t,seed=seed,task='total' if seed<43 else 'peak',
                    prompt=a['prompt'],generated=a['generated'],finish=a['finish'],elapsed_s=a['elapsed'],
                    prefill_tps=a['prefill_tps'],decode_tps=a['decode_tps'],fenced=int(g['fenced']),
                    extra_functions=len(funcs)-1,raw_pass=solved*(not g['fenced']),solved=solved,cases=sum(g['checks']),status=g['status'],
                    integrated=int(all(g['integrated']) and a['finish']=='stop'),integrated_cases=sum(g['integrated']),
                    **dict(zip(KEYS,names)),old_only=names.count('old'),mixed=names.count('both'),
                    current_only=names.count('current'),answer_sha256=digest(a['answer'])))
            details.extend(group)
            def total(k):return sum(r[k] for r in group)
            def avg(k):return round(mean(r[k] for r in group),3)
            summary.append(dict(model=model,target=t,min_prompt=min(r['prompt'] for r in group),
                max_prompt=max(r['prompt'] for r in group),raw_pass=total('raw_pass'),passed=total('solved'),
                cases_passed=total('cases'),integrated=total('integrated'),integrated_cases=total('integrated_cases'),
                replies_with_old=sum(r['old_only']>0 for r in group),
                old_only=total('old_only'),mixed=total('mixed'),current_only=total('current_only'),extra_functions=total('extra_functions'),
                elapsed_s=avg('elapsed_s'),prefill_tps=avg('prefill_tps'),decode_tps=avg('decode_tps')))
    write('details.csv',details)
    write('summary.csv',summary)
    print('96 responses and grades, 576 checks, 384 name classifications verified.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Use Python without -O')
    verify()
