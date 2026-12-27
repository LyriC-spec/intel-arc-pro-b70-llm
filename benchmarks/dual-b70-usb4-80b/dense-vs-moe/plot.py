"""Plot the measured counts directly from summary.csv (standard library)."""
import csv
from html import escape
from pathlib import Path

here = Path(__file__).resolve().parent
with (here/'summary.csv').open() as f:
    data = {(int(r['target']),r['model']):r for r in csv.DictReader(f)}
models = [('27B','Qwen3.8 27B','Dense'), ('35B','Qwen4 35B','MoE'), ('80B','Qwen3-Next 80B','MoE · prior run')]
targets = sorted({n for n,model in data})
assert len(targets)==8 and len(data)==24
ink,muted,teal,orange,pink = '#f2f6fe','#c1ccde','#53dcc2','#ffb667','#f583a9'
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="620" viewBox="0 0 1040 620">',
       '<title>Correct revisions, previous codes and other errors by model and journal length</title>',
       '<rect width="1040" height="620" rx="14" fill="#101b29"/>',
       '<g font-family="DejaVu Sans, sans-serif">']


def text(x,y,value,size=17,color=ink,bold=400):
    svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{bold}">{escape(str(value))}</text>')


def rect(x,y,w,h,color):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{color}"/>')


text(30,41,'Which version did each model return?',27,ink,700)
text(30,71,'Same German journals on two Arc Pro B70 cards  ·  256K window  ·  FP16 K and V',17,muted)
for i,(k,c) in enumerate([('Current',teal),('Previous',orange),('Other error',pink)]):
    rect(31+153*i,94,15,15,c)
    text(55+153*i,108,k,16)
text(572,108,'Numbers show current / previous / other',16,muted)
text(30,174,'Input',16,muted)
for i,(model,title,kind) in enumerate(models):
    text(176+288*i,151,title,19,ink,700)
    text(176+288*i,175,kind,15,muted)
for j,n in enumerate(targets):
    y=191+44*j
    if j%2==0:
        rect(16,y,1008,42,'#1b2b3d')
    text(30,y+27,'240,000' if n==240000 else f'{n//1024}K')
    for i,(model,title,kind) in enumerate(models):
        r=data[n,model]
        x=176+i*288
        counts=[int(r[k]) for k in ('current','stale','other')]
        total=sum(counts)
        assert total==int(r['updates'])==(8 if n==240000 else 16)
        p=x
        for num,col in zip(counts,[teal,orange,pink]):
            for k in range(num):
                rect(p,y+12,144//total-2,18,col)
                p+=144//total
        text(x+153,y+27,' / '.join(map(str,counts)),15)
text(30,570,'Each block represents one revision. Each row covers four journals except 240,000 (two journals).',16,muted)
text(30,597,'K = 1,024 tokens. Targets follow the 80B run. The same text can yield different token counts.',16,muted)
svg.append('</g></svg>')
(here/'revisions.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')
