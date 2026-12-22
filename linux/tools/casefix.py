"""Create build/casefix/: aliases for headers included with a different letter case.

Run after the Gamebryo Linux patch has been applied:

    python3 linux/tools/casefix.py [extra include dir ...]
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'build', 'casefix')
SOURCES = [os.path.join(ROOT, 'build', 'gamebryo', 'src'), os.path.join(ROOT, 'src')]
HEADER_DIRS = [os.path.join(ROOT, 'linux', 'compat', 'include')] + sys.argv[1:]

have = {}
for top in SOURCES:
    for dirpath, _, names in os.walk(top):
        for name in names:
            if name.lower().endswith(('.h', '.inl')):
                have.setdefault(name.lower(), os.path.join(dirpath, name))
for directory in HEADER_DIRS:
    if os.path.isdir(directory):
        for name in os.listdir(directory):
            have.setdefault(name.lower(), os.path.join(directory, name))

SYSTEM_DIRS = ['/usr/include']

os.makedirs(OUT, exist_ok=True)
for name in os.listdir(OUT):
    os.unlink(os.path.join(OUT, name))
count = 0
for top in SOURCES:
    for dirpath, _, names in os.walk(top):
        for name in names:
            if not name.lower().endswith(('.h', '.inl', '.cpp')):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding='utf-8') as source:
                contents = source.read()
            for include in re.findall(r'^[ \t]*#[ \t]*include[ \t]*[<"]([^>"]+)[>"]', contents, re.M):
                if '/' in include or '\\' in include:
                    continue
                real = have.get(include.lower())
                if any(os.path.exists(os.path.join(directory, include)) for directory in SYSTEM_DIRS):
                    continue
                link = os.path.join(OUT, include)
                if real and os.path.basename(real) != include and not os.path.lexists(link):
                    os.symlink(real, link)
                    count += 1

print('%d case fixes -> %s' % (count, OUT))
