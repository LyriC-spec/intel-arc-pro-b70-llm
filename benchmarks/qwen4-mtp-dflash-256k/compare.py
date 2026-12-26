"""Pair B70 and T4 request CSVs using Python 3. Run in this directory."""
import csv
import hashlib
import statistics
import sys
from pathlib import Path

T4_SHA256 = "04c4590c6d7041f65577b456dfdb679590409b33bec1b59b37b382ee10649882"
MODES = ('base0','mtp1','mtp3','mtp7','d43','d47','d83','d87')
TASKS = (('main',4096),('main',240000),('follow',240000),('prose',0),('sql',0))

def read(path):
    data = {}
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row['mode'] in ('mtpm3','mirror0'):
                continue
            key = row['mode'], row['task'], int(row['target']), int(row['seed'])
            assert key not in data and row['finish'] == 'stop', key
            data[key] = row
    return data

def aggregate(rows, prefix):
    def avg(field):
        return statistics.mean(float(r[field]) for r in rows)
    def total(field):
        return sum(int(r[field]) for r in rows)
    proposed = total('proposed')
    result = dict(decode_tps=round(avg('decode_tps'),4),
                  prefill_tps=round(avg('prefill_tps'),4),
                  prompt_s=round(avg('prompt_ms')/1000,4),
                  elapsed_s=round(avg('elapsed_s'),4),
                  generated=avg('generated'),
                  acceptance_pct=round(100*total('accepted')/proposed,3) if proposed else '',
                  score=total('score'),out_of=total('out_of'),
                  gpu_wh=round(avg('gpu_j')/3600,5))
    return {prefix+k:v for k,v in result.items()}

def compare(b70, t4):
    keys = {(m,t,n,s) for m in MODES for t,n in TASKS for s in (41,42)}
    assert keys == set(t4) == set(b70)
    for k in keys:
        b,t = b70[k],t4[k]
        for col in ('context','kv','batch','ubatch','method','draft_quant','limit','rows','input_hash'):
            assert b[col] == t[col], (k,col)
        if k[1] == 'follow':
            assert min(int(b['cached']),int(t['cached'])) > 239000
        else:
            assert b['prompt'] == t['prompt'] and b['cached'] == t['cached'] == '0'
    for mode in MODES:
        for task,target in TASKS:
            pair = [(mode,task,target,s) for s in (41,42)]
            b = aggregate([b70[k] for k in pair],'b70_')
            t = aggregate([t4[k] for k in pair],'t4_')
            yield dict(mode=mode,task=task,target=target,seeds=2,**b,**t,
                       b70_decode_ratio=round(b['b70_decode_tps']/t['t4_decode_tps'],4),
                       t4_time_over_b70=round(t['t4_elapsed_s']/b['b70_elapsed_s'],4))

if __name__ == '__main__':
    source = Path(sys.argv[1] if len(sys.argv)>1 else 't4/requests.csv')
    raw = source.read_bytes().replace(b'\r\n',b'\n')
    assert hashlib.sha256(raw).hexdigest() == T4_SHA256, "Check the T4 source revision"
    rows = list(compare(read('requests.csv'),read(source)))
    with open('paired.csv','w',newline='',encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print("Paired 80 requests per system, wrote 40 means to paired.csv")
