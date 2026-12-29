"""Run in the data directory with a local, reviewed Docker image."""
import json, tempfile, shutil, os, subprocess as sp
from pathlib import Path
from project import SEEDS, TARGETS

image=os.environ['GRADER_IMAGE']
rows=list(map(json.loads,Path(os.environ.get('ANSWERS','responses.jsonl')).read_text().splitlines()))
assert len(rows)==96 and {(r['label'],r['target'],r['seed']) for r in rows}=={
    (m,t,s) for m in ['35B','27B','Next','Coder'] for t in TARGETS for s in SEEDS}
with tempfile.TemporaryDirectory() as d:
    os.chmod(d,0o755)
    for f in ('project.py','grade.py','integration.py'):
        p=Path(d)/f
        shutil.copyfile(f,p)
        p.chmod(0o444)
    for row in rows:
        code=row['answer'] or ''
        name='revision-grader-'+str(os.getpid())
        args=['docker','run','--rm','--pull=never','--name',name,'--network=none',
              '--read-only','--cap-drop=ALL','--security-opt=no-new-privileges',
              '--user=65534:65534','--pids-limit=24','--memory=256m','--cpus=1',
              '--ulimit','cpu=5:6','--ulimit','core=0','--ulimit','fsize=16384:16384',
              '-v',d+':/checks:ro','-i','--entrypoint','python3',image,'-B','-E','-s',
              '/checks/grade.py',str(row['seed'])]
        def run(script):
            args[-2]='/checks/'+script
            with tempfile.TemporaryFile() as output:
                try:
                    p=sp.run(args,input=code.encode(),stdout=output,stderr=sp.DEVNULL,timeout=18)
                    output.seek(0)
                    data=json.loads(output.read(8192))
                    assert p.returncode==0 and len(data['checks'])==6 and len(data['names'])==4
                except sp.TimeoutExpired:
                    sp.run(['docker','kill',name],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
                    data=dict(fenced=False,status='timeout',checks=[False]*6,names=['unknown']*4)
            return data
        data=run('grade.py')
        integrated=run('integration.py')
        assert data['names']==integrated['names'] and data['fenced']==integrated['fenced']
        print(json.dumps(dict(label=row['label'],target=row['target'],seed=row['seed'],**data,
                              integrated=integrated['checks'],integration_status=integrated['status'])),flush=True)
