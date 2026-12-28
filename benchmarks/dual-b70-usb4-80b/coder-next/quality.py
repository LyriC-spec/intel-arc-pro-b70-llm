"""Small offline checks for the two short tasks, using only the Python standard library."""
import re
import sqlite3

FIXTURES = [
    [],
    [('A', 1), ('A', 0), ('B', -1), ('C', None)],
    [('C', 9), ('C', 9), ('C', -5), ('C', None), ('A', 10), ('A', 8),
     ('D', 19), ('D', 1), ('D', 0), ('E', 99), ('F', 0), ('F', 0)],
    [('T4', 10), ('T4', 10), ('T4', 10), ('B70', 2), ('B70', 7),
     ('B70', -7), ('B70', 8), ('B70', 13), ('B', None), ('B', 50)],
    [('e', -3), ('e', 8), ('e', 1), ('q', 3), ('q', 2), ('p', 2),
     ('p', 1), ('p', 4), ('p', 2), ('y', 0), ('y', 11), ('y', -1)]
]

def expected(rows):
    groups = {}
    for card, value in rows:
        if value is not None and value > 0:
            groups.setdefault(card, []).append(value)
    return sorted(((k, sum(v)) for k,v in groups.items() if len(v) >= 2),
                  key=lambda p: (-p[1], p[0]))

def score_sql(answer):
    """Only allow a single SELECT over the in-memory fixture."""
    q = answer.strip()
    if not re.match(r'(?i)^(select|with)\b', q) or len(q) > 4000:
        return 0
    def permit(action, arg1, arg2, db, trigger):
        allowed = (action == sqlite3.SQLITE_SELECT or
                   (action == sqlite3.SQLITE_READ and arg1 == 'messung') or
                   (action == sqlite3.SQLITE_FUNCTION and arg2.lower() in
                    ('sum','count','total','coalesce','iif','max','min','ifnull','cast')))
        return sqlite3.SQLITE_OK if allowed else sqlite3.SQLITE_DENY
    passed = 0
    for rows in FIXTURES:
        con = sqlite3.connect(':memory:')
        try:
            con.execute('CREATE TABLE messung(karte TEXT, wert INTEGER)')
            con.executemany('INSERT INTO messung VALUES (?,?)', rows)
            con.execute('PRAGMA query_only=ON')
            con.set_authorizer(permit)
            con.set_progress_handler(lambda: 1, 20000)
            got = con.execute(q).fetchmany(32)
            passed += int(got == expected(rows))
        except sqlite3.Error:
            pass
        finally:
            con.close()
    return passed

def words(answer):
    return len(answer.split())
