"""Regenerate the elapsed-time chart from the two 16K trials per placement."""
import csv
from pathlib import Path
from statistics import mean

here = Path(__file__).resolve().parent
with (here/'requests.csv').open(encoding='utf-8', newline='') as f:
    data = list(csv.DictReader(f))

svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="432" viewBox="0 0 1000 432" role="img" aria-labelledby="title desc">
<title id="title">Time to a complete 16K lookup with Qwen3-Next-80B-A3B</title>
<desc id="desc">The two-card equal layer split finishes in about 12 seconds. One card with CPU expert offload takes about 71 or 88 seconds.</desc>
<rect width="1000" height="432" rx="14" fill="#101b29"/>
<g font-family="system-ui, sans-serif" fill="#f3f7fd">
<text x="34" y="47" font-size="26" font-weight="650">Qwen3-Next 80B · Time to a complete answer</text>
<text x="34" y="78" fill="#c6d6e5" font-size="17">16K input · 151 output tokens · Mean of two requests · Lower is better</text>
<rect x="34" y="103" width="15" height="15" rx="2" fill="#52d1be"/>
<text x="58" y="116" font-size="16">Input processing</text>
<rect x="237" y="103" width="15" height="15" rx="2" fill="#ffbc5b"/>
<text x="261" y="116" font-size="16">Generation</text>
<text x="953" y="116" text-anchor="end" fill="#c6d6e5" font-size="16">Labels show total request time</text>''']
for tick in range(0,91,15):
    x=288+tick*6.4
    svg.append(f'<path d="M{x} 149v188" stroke="#30455b"/><text x="{x}" y="360" text-anchor="middle" fill="#cad7e4" font-size="15">{tick} s</text>')
for i,(mode,name) in enumerate([('rear40','1× B70 · 40 Gbit/s + CPU'),
                              ('front80','1× B70 · 80 Gbit/s + CPU'),
                              ('rear-first-1-1','2× B70 · 1:1 layer split')]):
    rows=[r for r in data if r['mode']=='next-'+mode and r['task']=='main' and r['target']=='16384']
    assert len(rows)==2
    def avg(field):
        return mean(float(r[field]) for r in rows)
    a,b=avg('prompt_ms')*.0064,avg('decode_ms')*.0064
    y=162+65*i
    svg.append(f'<text x="34" y="{y+22}" font-size="17">{name}</text>')
    svg.append(f'<rect x="288" y="{y}" width="{a:.3f}" height="31" fill="#52d1be"/>')
    svg.append(f'<rect x="{288+a:.3f}" y="{y}" width="{b:.3f}" height="31" fill="#ffbc5b"/>')
    svg.append(f'<text x="{302+a+b:.2f}" y="{y+22}" font-size="18" font-weight="650">{avg("elapsed_s"):.2f} s</text>')
svg.append('''<text x="34" y="404" font-size="16" fill="#c6d6e5">Single card: expert weights from 18 blocks on CPU. Dual: all model weights on GPU. Model load excluded.</text>
</g></svg>''')
(here/'elapsed.svg').write_text('\n'.join(svg)+'\n', encoding='utf-8')
