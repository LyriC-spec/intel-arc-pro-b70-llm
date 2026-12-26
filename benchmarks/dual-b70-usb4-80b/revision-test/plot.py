"""Plot each of the four revised codes per journal from the checked field data."""
import csv
from pathlib import Path

here = Path(__file__).resolve().parent
with (here/'fields.csv').open(encoding='utf-8') as f:
    fields = [r for r in csv.DictReader(f) if r['task']=='main' and r['previous']]
sizes = sorted({int(x['target']) for x in fields})
height = 225+48*len(sizes)
colors = {'correct':'#54d4bd','old':'#ffaf62','other':'#f687ab'}
svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}" role="img" aria-labelledby="heading info">
<title id="heading">Which code did Qwen3-Next 80B return?</title>
<desc id="info">Each square shows one revised code. A check mark means current and a cross means the earlier value. The last row uses two previous journals.</desc>
<rect width="1000" height="{height}" rx="14" fill="#101b29"/>
<g font-family="system-ui,sans-serif" fill="#f3f7fd">
<text x="34" y="46" font-size="26" font-weight="650">Qwen3-Next 80B · Which code did the model return?</text>
<text x="34" y="76" font-size="17" fill="#d5dde5">Two Arc Pro B70 cards · 256K window · FP16 KV · Four revisions per journal</text>''']
for x,label,tag in [(34,'Current','correct'),(181,'Previous','old'),(336,'Other','other')]:
    svg.append(f'<rect x="{x}" y="98" width="16" height="16" rx="3" fill="{colors[tag]}"/><text x="{x+25}" y="112" font-size="16">{label}</text>')
svg.append('<text x="34" y="155" font-size="17">Input</text><text x="883" y="155" text-anchor="middle" font-size="17">Previous / tested</text>')
for i in range(4):
    svg.append(f'<text x="{218+i*166}" y="155" font-size="17" text-anchor="middle">Seed {41+i}</text>')
for i,n in enumerate(sizes):
    rows = [r for r in fields if int(r['target'])==n]
    y = 172+i*48
    label = f'{n//1024}K' if n%1024==0 else f'{n:,}'
    svg.append(f'<text x="34" y="{y+21}" font-size="17">{label}</text>')
    for j in range(4):
        values = [r for r in rows if int(r['seed'])==41+j]
        x = 151+166*j
        if not values:
            svg.append(f'<path d="M{x+60} {y+15}h14" stroke="#a2b3c6" stroke-width="2"/>')
            continue
        assert len(values)==4
        for k,r in enumerate(values):
            a = x+k*35
            tag = r['result']
            svg.append(f'<rect x="{a}" y="{y}" width="29" height="29" rx="5" fill="{colors[tag]}"/>')
            if tag=='correct':
                path = f'M{a+7} {y+15}l5 5 10 -11'
            elif tag=='old':
                path = f'M{a+9} {y+9}l11 11 m0 -11 l-11 11'
            else:
                path = f'M{a+14} {y+6}v10 m0 5 v1'
            svg.append(f'<path d="{path}" fill="none" stroke="#142331" stroke-width="2.6" stroke-linecap="round"/>')
    count=sum(x['result']=='old' for x in rows)
    svg.append(f'<text x="883" y="{y+21}" font-size="19" text-anchor="middle">{count} / {len(rows)}</text>')
svg.append(f'<text x="34" y="{height-23}" font-size="15" fill="#c6d6e5">Input targets use 1,024 tokens per K. The 240,000 row reuses the earlier two runs. A dash means no run.</text></g></svg>')
(here/'revisions.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')
