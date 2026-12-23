"""One isolated device per process. Read JSON commands on stdin, emit one result per line."""
import hashlib, json, os, subprocess as sp, sys, time, urllib.request as web
from pathlib import Path

MODEL = os.getenv('MODEL', '/models/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf')
SERVER = os.getenv('SERVER', '/src/build/bin/llama-server')
BASE = 'http://127.0.0.1:18881/'
OPTIONS = """--batch-size 4096 --ubatch-size 1024 --device SYCL0 --gpu-layers all
--split-mode none --main-gpu 0 -fit off --override-tensor per_layer_token_embd.weight=CPU,token_embd.weight=SYCL0
--no-host --parallel 1 --cache-ram 0 --no-context-shift --flash-attn on
--cache-type-k q8_0 --cache-type-v q8_0 --host 127.0.0.1 --port 18881 -lv 4
--jinja --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 --ctx-size 262144""".split()
server = None
def stop():
    global server
    if server is not None:
        if server.poll() is None:
            server.terminate()
        server.wait()
        server = None

def start():
    global server
    stop()
    args = [SERVER,*OPTIONS,'-m',MODEL,'--alias','qwen4']
    t = time.monotonic()
    server = sp.Popen(args,stdin=sp.DEVNULL,stdout=sys.stderr)
    while time.monotonic() - t < 300:
        if server.poll() is not None:
            raise RuntimeError('server exited')
        try:
            with web.urlopen(BASE+'health',timeout=1) as r:
                if json.load(r).get('status')=='ok':
                    return {'start_s': time.monotonic()-t}
        except (OSError,ValueError):
            pass
        time.sleep(.1)
    raise RuntimeError('health timeout')

def post(path, body):
    with web.urlopen(web.Request(BASE+path, json.dumps(body).encode(),
                                {'Content-Type':'application/json'}),timeout=120) as r:
        return json.load(r)

def payload(n):
    # Synthetic data only. Keep both ends of a rendered chat, shortening the table in the middle.
    table = ''.join(f'Zone {i%23} | Station {i} | Wind {i*7%51} km/h | Regen {i*13%41} mm\n'
                    for i in range(1,4501))
    task = ('Hier stehen synthetische Messwerte.\n'+table+
            'Erkläre in einem längeren Bericht, wie man Regen und Wind statistisch auswertet. '
            'Nenne konkrete Beispiele und erläutere die Grenzen der Daten.')
    rendered = post('apply-template',{'messages':[{'role':'user','content':task}]})['prompt']
    tokens = post('tokenize',{'content':rendered,'add_special':True,'parse_special':True})['tokens']
    assert len(tokens)>=n>=256
    return tokens[:n-128]+tokens[-128:]

def run(n, count=200):
    prompt=payload(n)
    data = dict(prompt=prompt,n_predict=count,seed=42,temperature=1.0,top_p=0.95,top_k=20,min_p=0.0,stream=True,
                cache_prompt=False,ignore_eos=True,return_tokens=True)
    req=web.Request(BASE+'completion',json.dumps(data).encode(),{'Content-Type':'application/json'})
    ttft=None
    output=[]
    ids=[]
    end={}
    t=time.monotonic()
    with web.urlopen(req,timeout=600) as r:
        for line in r:
            if not line.startswith(b'data: '):
                continue
            if line.strip().endswith(b'[DONE]'):
                break
            event=json.loads(line[6:])
            if 'error' in event:
                raise RuntimeError(str(event['error'])[:200])
            s=event.get('content','')
            tok=event.get('tokens',[])
            if (s or tok) and ttft is None:
                ttft=time.monotonic()-t
            output.append(s)
            ids.extend(tok)
            if event.get('stop'):
                end=event
                break
    total=time.monotonic()-t
    timings=end['timings']
    def digest(x):
        return hashlib.sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
    return dict(ttft_s=ttft,wall_s=total,input_hash=digest(prompt),
                output_hash=digest(ids if ids else ''.join(output)),returned_ids=len(ids),
                **{k:timings[k] for k in ('prompt_n','prompt_ms','predicted_n','predicted_ms',
                        'draft_n','draft_n_accepted','cache_n') if k in timings})

def perform(x):
    op=x['op']
    if op=='stop':
        stop()
        return {}
    if op=='start':
        return start()
    if op=='text':
        return run(x['n'],x.get('count',200))
    if op=='prime':
        for name in (MODEL,MODEL.replace('00001-of-00002','00002-of-00002')):
            with open(name,'rb') as f:
                while f.read(8<<20):
                    pass
        return {}
    raise ValueError(op)

if __name__=='__main__':
    try:
        for line in sys.stdin:
            print(json.dumps(perform(json.loads(line))),flush=True)
    finally:
        stop()
