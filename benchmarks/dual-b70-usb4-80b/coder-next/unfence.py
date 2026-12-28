"""Remove a single outer Markdown fence, preserving the code inside."""
import json
from pathlib import Path
import re
import sys

pattern = re.compile(r'\s*```(?:python3?|sql)?[ \t]*\r?\n(.*?)^```[ \t]*\s*\Z', re.I | re.S | re.M)
for line in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines():
    row = json.loads(line)
    found = pattern.fullmatch(row['answer'])
    if found and '```' not in found[1]:
        row['answer'] = found[1]
    print(json.dumps(row, ensure_ascii=False))
