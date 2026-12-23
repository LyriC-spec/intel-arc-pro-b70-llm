"""Run with two idle, isolated worker processes. See README for the required environment."""
from contextlib import ExitStack
from pathlib import Path
import datetime
import json
import subprocess
import sys

def connect(stack, cmd):
    p = stack.enter_context(subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                             text=True, bufsize=1))
    def call(op, **args):
        print(json.dumps(dict(op=op, **args)), file=p.stdin, flush=True)
        s=p.stdout.readline()
        if not s:
            raise RuntimeError(f'{cmd[0]} stopped while handling {op}')
        return json.loads(s)
    return call

def series(workers, label, op, **args):
    for pair in range(1,7):
        result = []
        for port in ('HV' if pair%2 else 'VH'):
            stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
            r=workers[port](op, **args)
            if op=='start':
                workers[port]('stop')
            if op=='text':
                if r['prompt_n']!=args['n'] or r['predicted_n']!=200 or r.get('cache_n',0):
                    raise RuntimeError(f'Check prompt, cache and length: {r}')
            result.append(dict(test=label,pair=pair,port=port,start_utc=stamp,**r))
        if op=='text' and result[0]['input_hash']!=result[1]['input_hash']:
            raise RuntimeError('Prompt mismatch')
        print(json.dumps(result),flush=True)

def main():
    moe='--moe' in sys.argv
    if moe:
        sys.argv.remove('--moe')
    if len(sys.argv)!=3:
        sys.exit('Usage: python3 replay.py [--moe] /path/to/worker-H /path/to/worker-V > my-pairs.jsonl')
    with ExitStack() as stack:
        workers={k:connect(stack,[str(Path(arg).resolve())]) for k,arg in zip('HV',sys.argv[1:])}
        if moe:
            for layers in (0,8):
                for w in workers.values():
                    w('start',mtp=False,cpu_layers=layers)
                    w('text',n=1024,count=24)
                series(workers,'ornith_cpu'+str(layers),'text',n=9500)
                for w in workers.values():
                    w('stop')
            return
        series(workers,'copy','copy')
        for w in workers.values():
            w('prime')
            w('start',mtp=False)
            w('stop')
        series(workers,'load','start',mtp=False)
        for profile in ('plain','mtp'):
            for w in workers.values():
                w('start',mtp=profile=='mtp')
                w('text',n=1024,count=24)
            for n in (9500,86000):
                series(workers,profile+str(n),'text',n=n)
            for w in workers.values():
                w('stop')

if __name__=='__main__':
    main()
