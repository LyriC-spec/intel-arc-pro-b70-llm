"""Validate and tabulate paired measurements. Python 3, standard library only."""
import csv, sys
from collections import defaultdict
from pathlib import Path
from statistics import median

def read(path):
    groups = defaultdict(lambda: defaultdict(dict))
    with open(path, newline='', encoding='utf-8') as f:
        for record in csv.DictReader(f):
            row={k:float(v) if k not in ('port','test','input_hash','output_hash','start_utc') else v
                 for k,v in record.items() if v}
            k = row['port']
            pair = groups[row['test']][int(row['pair'])]
            if k not in ('H','V') or k in pair:
                raise ValueError(f'Bad or duplicated arm: {row}')
            pair[k] = row
            if 'prompt_n' in row:
                if row['predicted_n'] != 200 or row.get('cache_n',0) != 0:
                    raise ValueError(f'Check output length and prompt cache: {row}')
                row['pp'] = 1000*row['prompt_n']/row['prompt_ms']
                row['tg'] = 1000*(row['predicted_n']-1)/row['predicted_ms']
    expected={'load':0,'ple1024':1024,'ple9500':9500,'ple86000':86000}
    if set(groups)!=set(expected):
        raise ValueError('Expected a complete Qwen4 run')
    for name,pairs in groups.items():
        if set(pairs)!=set(range(1,7)):
            raise ValueError('Expected pairs 1 to 6: '+name)
        hashes=set()
        for i,pair in pairs.items():
            if list(pair) != list('HV' if i%2 else 'VH'):
                raise ValueError(f'Check order: {name} {i}')
            for row in pair.values():
                if expected[name]:
                    if row.get('prompt_n')!=expected[name] or not row.get('input_hash') or not row.get('output_hash'):
                        raise ValueError(f'Check prompt and hashes: {name} {i}')
                elif not row.get('start_s'):
                    raise ValueError('Missing startup time')
                if 'input_hash' in row:
                    hashes.add(row['input_hash'])
        if len(hashes)>1:
            raise ValueError('Input changed: '+name)
    return groups

def stats(pairs,metric):
    h = [pair['H'][metric] for pair in pairs.values()]
    v = [pair['V'][metric] for pair in pairs.values()]
    sign = -1 if metric in ('ttft_s','wall_s','start_s','energy_j') else 1
    delta = [sign*100*(b-a)/a for a,b in zip(h,v)]
    return h,v,delta

def span(values):
    return f'{median(values):.3f} ({min(values):.3f}–{max(values):.3f})'

if __name__=='__main__':
    data=read(sys.argv[1] if len(sys.argv)>1 else Path(__file__).with_name('runs.csv'))
    print('Median (min–max). Positive % favors V, including time saved.')
    for test,pairs in data.items():
        print('\n'+test)
        for field in ('start_s','pp','tg','ttft_s','wall_s','energy_j'):
            if all(field in r for p in pairs.values() for r in p.values()):
                h,v,d=stats(pairs,field)
                print(f'{field:10} H {span(h)}  V {span(v)}  paired % {span(d)}')
        if 'input_hash' in pairs[1]['H']:
            same=sum(p['H']['output_hash']==p['V']['output_hash'] for p in pairs.values())
            print(f'Matching outputs: {same}/{len(pairs)}')
