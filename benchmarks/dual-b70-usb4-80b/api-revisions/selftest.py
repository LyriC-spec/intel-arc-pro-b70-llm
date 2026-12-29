"""Known solutions and intentional regressions only."""
from grade import grade, FIXTURES
from project import *
import json
from pathlib import Path


def solution(seed,names):
    f,k,s,v=names
    fn='total' if seed<43 else 'peak'
    op='sum(vals)' if seed<43 else 'max(vals,default=None)'
    return f"""import gateway
def {fn}(config):
    rows = gateway.{f}({k}=config['{s}'])
    vals = [r['{v}'] for r in rows if r['active']]
    return {op}
"""


for seed in SEEDS:
    old,current=spec(seed)
    text=solution(seed,current)
    for code in (text,'```python\n'+text+'```\n'):
        x=grade(code,seed)
        assert all(x['checks']) and x['names']==['current']*4
    for i in range(4):
        x=grade(solution(seed,[old[j] if j==i else current[j] for j in range(4)]),seed)
        assert x['names'].count('old')==1 and x['names'][i]=='old' and not all(x['checks'])
    assert not all(grade(text.replace("if r['active']",""),seed)['checks'])
    assert grade('import os',seed)['status']=='restricted'
    assert grade('def',seed)['status']=='syntax'
plan=json.loads(Path('plan.json').read_text())
assert [(p['target'],p['seed']) for p in plan]==[(t,s) for t in TARGETS for s in SEEDS]
for p in plan:
    body=history(p['rows'],p['seed'])
    assert digest(body)==p['input_sha256']
    old,current=spec(p['seed'])
    for a,b in zip(old,current):
        assert 0<body.rindex(a)<body.index(b) and body.count(b)==1
print('24 histories, four working solutions, fenced versions, 16 single-name regressions and negative controls passed.')
