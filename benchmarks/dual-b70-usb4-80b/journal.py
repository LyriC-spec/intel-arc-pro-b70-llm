import random,re,hashlib
places=['Ahornfeld','Birkenau','Dornheim','Eichental','Falkenort','Ginsterau','Hirschwalde','Kieselberg','Lindenried','Moosburg','Nussbach','Quellborn','Sonnenau','Waldhagen']
def build(rows,seed):
    rng=random.Random(938421+seed)
    names=places.copy()
    rng.shuffle(names)
    codes=rng.sample(range(100000,1000000),16)
    expected={name:str(codes[i]) if i<12 else 'FEHLT' for i,name in enumerate(names)}
    old={names[8+i]:str(codes[12+i]) for i in range(4)}
    entries={}
    def insert(n,x):entries[n]=f'\nSchrankregister | Standort {x[0]} | gültiger Schrankcode {x[1]}.\n'
    for i,x in enumerate(old.items()):insert((2*i+1)*rows//24,x)
    for i,x in enumerate(list(expected.items())[:12]):insert((2*i+1)*rows//24 if i>=4 else (2*i+2)*rows//24,x)
    a=['Lies das vollständige Betriebsjournal. Bei mehreren Einträgen pro Standort gilt immer der letzte Schrankcode in Leserichtung.\n']
    for i in range(rows):
        if i in entries:a.append(entries[i])
        a.append(f'Protokoll {i+1}, Halle {rng.randrange(100)}. Im Abschnitt {rng.choice(["Nord","West","Ost","Süd"])} meldet der Sensor {rng.randrange(4,39)} Grad. Die Anlage lief {rng.randrange(180)} Minuten. Bei der Kontrolle war der Filter {rng.choice(["sauber","trocken","feucht","verstaubt"])}.\n')
    order=places.copy()
    rng.shuffle(order)
    a.append('Ende des Journals. Gib für jeden der folgenden Standorte den zuletzt genannten Schrankcode mit sechs Ziffern an. Bei fehlendem Standort schreibe FEHLT. Antworte nur mit einer Zeile pro Ort im Format Ortsname=Code. Gesucht sind '+', '.join(order)+'.')
    return ''.join(a),expected,old,names[9]
def score(answer,expected,old):
    found={}
    for name in expected:
        values=re.findall(r'(?im)\b'+name+r'\b[^\n\d]{0,20}?(\b\d{6}\b|\bFEHLT\b)',answer or '')
        if len(values)==1:found[name]=values[0].upper()
    return dict(correct=sum(found.get(k)==v for k,v in expected.items()),stale=sum(found.get(k)==v for k,v in old.items()),missing=sum(found.get(k)=='FEHLT' for k,v in expected.items() if v=='FEHLT'),parsed=len(found))
