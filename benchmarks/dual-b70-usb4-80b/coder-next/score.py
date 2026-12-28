"""One disposable, offline, unprivileged container per generated solution."""
from pathlib import Path
import tempfile, json, os, subprocess as sp
from hashlib import sha256
import shutil

image=os.environ['GRADER_IMAGE']
tasks=json.loads(Path('tasks.json').read_text())
answers=[json.loads(line) for line in Path(os.environ.get('ANSWERS','solutions.jsonl')).read_text().splitlines()]
assert len(answers)==12 and {(r['label'],r['part']) for r in answers}=={(l,k) for k in tasks for l in ['Coder','35B']}
with tempfile.TemporaryDirectory() as d:
    os.chmod(d,0o755)
    for f in ('grade.py','cases.py','quality.py'):
        p=Path(d)/f
        shutil.copyfile(f,p)
        p.chmod(0o444)
    for row in answers:
        task=row['part']
        assert row['sha256']==sha256(tasks[task].encode()).hexdigest()
        code=row['answer'] or ''
        total=5 if task=='sql' else 8
        name='b70-coder-grader-'+str(os.getpid())
        args=['docker','run','--rm','--pull=never','--name',name,'--network=none',
              '--read-only','--cap-drop=ALL','--security-opt=no-new-privileges',
              '--user=65534:65534','--pids-limit=24','--memory=256m','--cpus=1',
              '--ulimit','cpu=5:6','--ulimit','core=0','--ulimit','fsize=16384:16384',
              '-v',d+':/checks:ro','-i','--entrypoint','python3',image,'-B','-E','-s','/checks/grade.py',task]
        with tempfile.TemporaryFile() as output:
            try:
                p=sp.run(args,input=code.encode(),stdout=output,stderr=sp.DEVNULL,timeout=18)
                if p.returncode in (125,126,127):raise RuntimeError('container launch failed')
                output.seek(0)
                data=json.loads(output.read(8192))
                assert p.returncode==0 and data['total']==total and 0<=data['passed']<=total
            except sp.TimeoutExpired:
                sp.run(['docker','kill',name],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
                data=dict(passed=0,total=total,error='timeout')
            except (ValueError,KeyError,AssertionError,TypeError):
                data=dict(passed=0,total=total,error='inspect execution or output')
        print(json.dumps(dict(model=row['label'],task=task,**data)),flush=True)
