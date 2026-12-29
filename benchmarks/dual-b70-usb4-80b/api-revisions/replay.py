"""Send the original test histories to one local server. Print raw data, never execute a response."""
import argparse
import json
import time
import urllib.request
from project import *


def request(text,seed,limit):
    body=dict(model='bench',messages=[dict(role='user',content=text)],temperature=0.0,top_p=.95,
              top_k=64,min_p=0.0,seed=seed,cache_prompt=False,max_tokens=limit,stream=False)
    req=urllib.request.Request('http://127.0.0.1:18886/v1/chat/completions',
        json.dumps(body,ensure_ascii=False).encode(),{'Content-Type':'application/json'})
    started=time.monotonic()
    with urllib.request.urlopen(req,timeout=2400) as response:
        r=json.load(response)
    c=r['choices'][0]
    return dict(elapsed=round(time.monotonic()-started,4),timings=r['timings'],
                finish=c['finish_reason'],answer=c['message'].get('content') or '')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('label',choices=['35B','27B','Next','Coder'])
    parser.add_argument('--target',type=int,choices=TARGETS)
    args=parser.parse_args()
    if '25' not in request(WARM,42,160)['answer']:raise RuntimeError('warm-up failed')
    with open('plan.json',encoding='utf-8') as f:plan=json.load(f)
    for p in plan:
        if args.target and args.target!=p['target']:continue
        text=history(p['rows'],p['seed'])
        if digest(text)!=p['input_sha256']:raise ValueError('input mismatch')
        print(json.dumps(dict(label=args.label,**p,**request(text,p['seed'],1024))),flush=True)
