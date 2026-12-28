"""Grade one answer from stdin. Run only inside a disposable, offline, restricted container."""
import copy
import json
import sys
from cases import CASES, NAMES
from quality import score_sql


def exact(a,b):
    if type(a) is not type(b):
        return False
    if isinstance(a,list) or isinstance(a,tuple):
        return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
    return a==b


def check(fn,task):
    results=[]
    for args,expected in CASES[task]:
        given=copy.deepcopy(args)
        try:
            got=fn(*given)
            ok=expected is not ValueError and exact(got,expected)
        except ValueError:
            ok=expected is ValueError
        except BaseException:
            ok=False
        results.append(bool(ok and exact(args,given)))
    return results


def main():
    task=sys.argv[1]
    code=sys.stdin.read()
    if task=='sql':
        print(json.dumps(dict(passed=score_sql(code),total=5)))
        return
    scope={'__name__':'solution'}
    try:
        exec(compile(code,'<answer>','exec'),scope)
        checks=check(scope[NAMES[task]],task)
    except BaseException:
        checks=[False]*len(CASES[task])
    print(json.dumps(dict(passed=sum(checks),total=len(checks),checks=checks)))


if __name__=='__main__':
    main()
