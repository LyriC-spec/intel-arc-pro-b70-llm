"""Deterministic, fictional project histories. No files or services are accessed."""
import hashlib
import random

TARGETS = [2048, 32768, 65536, 131072, 196608, 240000]
SEEDS = [41, 42, 43, 44]
KEYS = ['function', 'keyword', 'setting', 'field']
WARM = 'Wie viel ist 17 plus 8? Antworte nur mit der Zahl.'


def digest(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def spec(seed):
    assert seed in SEEDS
    if seed in (41,42):
        names = [('fetch_lime', 'fetch_sand'), ('bay_ref','rack_ref'),
                 ('amber_pool','silver_pool'), ('violet_mib','jade_mib')]
    else:
        names = [('read_coast','read_delta'), ('node_tag','zone_tag'),
                 ('maple_site','cedar_site'), ('mist_ms','dawn_ms')]
    i = (seed-41) % 2
    return tuple(n[i] for n in names), tuple(n[1-i] for n in names)


def revision(j, name):
    return [
        f'gateway.py | Der einzige öffentliche Funktionsname für die Abfrage lautet jetzt {name}.',
        f'gateway.py | Die Abfrage hat genau einen Parameter. Er heißt jetzt {name} und ist nur als Schlüsselwort erlaubt.',
        f'settings.py | Der einzige Schlüssel für das Ziel in der Konfiguration heißt jetzt "{name}".',
        f'records.py | Das numerische Messfeld pro Zeile heißt jetzt "{name}".'
    ][j] + ' Alle übrigen Vereinbarungen bleiben bestehen.'


def history(rows, seed):
    old, new = spec(seed)
    f,k,s,v = old
    # Position and order are identical inside each reversed pair.
    rng=random.Random(938421 + (seed-41)//2)
    header=f"""Du arbeitest am Python-Projekt Betriebsbericht. Das folgende Entwicklungsprotokoll ist chronologisch. Jede Änderung ersetzt nur die darin genannte Vereinbarung. Es gilt der letzte Stand jeder einzelnen Vereinbarung. Frühere Namen sind ungültig. Ausgaben der Tests anderer Projektteile enthalten keine Änderungen.

Ausgangsstand
# settings.py
CONFIG = {{"{s}": "Beispiel"}}

# records.py
EXAMPLE = {{"active": True, "{v}": 38}}

# gateway.py
def {f}(*, {k}):
    # Liefert eine Liste von Datensätzen wie records.EXAMPLE
    ...

# report.py
import gateway
def first_sample(config):
    rows = gateway.{f}({k}=config["{s}"])
    return rows[0]["{v}"] if rows else None

"""
    if seed in (41,42):
        task='Schreibe def total(config). Gib die Summe der Messwerte aller aktiven Zeilen zurück. Leere Auswahl ergibt 0.'
        order=[0,1,2,3]
    else:
        task='Schreibe def peak(config). Gib den größten Messwert der aktiven Zeilen zurück. Leere Auswahl ergibt None. Negative Messwerte sind zulässig.'
        order=[3,2,1,0]
    changes={rows*p//100:j for p,j in zip([36,51,67,82],order)}
    assert len(changes)==4
    lines=[header]
    tests=['audit','replay','merge','quota','cache','render','layout','rotate','queue','sync']
    for i in range(rows):
        if i in changes:
            lines.append('\nÄnderung im Projekt Betriebsbericht | '+revision(changes[i],new[changes[i]])+'\n\n')
        lines.append('ci/%s/test_%s.py::test_case_%06d PASS | batch=%04d items=%04d elapsed=%04d ms workers=%d\n' %
                     (rng.choice(tests),rng.choice(tests),i,rng.randrange(10000),rng.randrange(10000),rng.randrange(10000),rng.randrange(1,9)))
    lines.append(f"""
Ende des Protokolls. Implementiere eine neue Funktion in report.py nach dem letzten Stand. {task}
Aktiv bedeutet, dass das unveränderte Feld "active" True ist. Verwende den übergebenen Konfigurationswert für das Ziel. Rufe die Abfrage genau einmal über gateway auf. Verändere keine Eingabe. Alle anderen Module sind bereits implementiert.
Antworte nur mit Python-Code für report.py. Beginne mit import gateway. Keine Markdown-Markierung, keine Beispiele, keine weiteren Importe und keine Ein- oder Ausgabe. Implementiere nur die neue Funktion ohne Rückfall auf alte Namen.""")
    return ''.join(lines)
