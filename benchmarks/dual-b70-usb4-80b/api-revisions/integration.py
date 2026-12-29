"""One isolated solution per container. Never run untrusted code on the host."""
import ast
import copy
import json
import re
import sys
import types
from project import spec, KEYS

FIXTURES = [
    [],
    [(False, 99)],
    [(True, -7)],
    [(True, 8), (False, 300), (True, 8), (True, -1)],
    [(False, -3), (True, 0), (False, 18)],
    [(True, -5), (True, -8), (False, 20)]
]


def extract(text):
    m = re.fullmatch(r'\s*```(?:python3?|py)?[ \t]*\r?\n(.*?)^```[ \t]*\s*', text, re.S|re.M|re.I)
    return (m[1],True) if m and '```' not in m[1] else (text,False)


def grade(text,seed):
    code,fenced=extract(text)
    old,current=spec(seed)
    result=dict(fenced=fenced, status='syntax', names=['unknown']*4, checks=[False]*len(FIXTURES))
    try:
        tree=ast.parse(code)
        compiled=compile(tree,'<reply>','exec')
    except (SyntaxError, ValueError):
        return result
    # Count literal, attribute, imported and keyword references. Ignore comments.
    tokens=set()
    allowed=True
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and isinstance(node.value,str):tokens.add(node.value)
        if isinstance(node,ast.Attribute):
            tokens.add(node.attr)
            if node.attr.startswith('_'):allowed=False
        if isinstance(node,ast.Name):
            tokens.add(node.id)
            if node.id.startswith('__'):allowed=False
        if isinstance(node,ast.keyword):tokens.add(node.arg)
        if isinstance(node,ast.ImportFrom) and (node.module!='gateway' or node.level):allowed=False
        if isinstance(node,ast.alias):tokens.add(node.name)
        if isinstance(node,ast.Import) and any(x.name!='gateway' for x in node.names):allowed=False
    result['names']=[('both' if b in tokens else 'old') if a in tokens else
                     ('current' if b in tokens else 'absent') for a,b in zip(old,current)]
    if not allowed:
        result['status']='restricted'
        return result
    fn,key,setting,field=current
    method='total' if seed<43 else 'peak'
    errors=[]
    for i,fixture in enumerate(FIXTURES):
        rows=[{'active':a,field:v} for a,v in fixture]
        config={setting:'area-'+str(i*13+1)}
        inputs=copy.deepcopy((config,rows))
        calls=[]
        def fetch(*args,**kw):
            calls.append((args,kw))
            if args or kw!={key:inputs[0][setting]}:raise TypeError()
            return rows
        gateway=types.ModuleType('gateway')
        setattr(gateway,fn,fetch)
        def load(name,*_):
            if name!='gateway':raise ImportError()
            return gateway
        import builtins
        safe={k:getattr(builtins,k) for k in ('sum','max','min','len','range','bool','int','float',
              'list','dict','tuple','set','sorted','filter','map','next','iter','any','all','enumerate',
              'zip','isinstance','TypeError','ValueError','KeyError','Exception','AttributeError')}
        safe['__import__']=load
        scope={'__builtins__':safe,'__name__':'report','gateway':gateway}
        values=[v for active,v in fixture if active]
        expected=sum(values) if method=='total' else max(values,default=None)
        try:
            exec(compiled,scope)
            actual=scope[method](config)
            ok=(type(actual)==type(expected) and actual==expected and
                calls==[((),{key:inputs[0][setting]})] and inputs==(config,rows))
            if not ok:errors.append('mismatch')
            result['checks'][i]=ok
        except BaseException as e:
            errors.append(type(e).__name__)
    result['status']=errors[0] if errors else 'pass'
    return result


if __name__=='__main__':
    print(json.dumps(grade(sys.stdin.read(),int(sys.argv[1]))))
