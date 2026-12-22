"""Class names from Gamebryo's own run-time type records (NiRTTI), and the vtables they belong to.

MSVC RTTI is off, but every NiObject-derived class, the engine's and the game's, has a static
NiRTTI object built by a dynamic initialiser:

    push <base class's NiRTTI or 0> ; push "ClassName" ; mov ecx, <this class's NiRTTI> ; call NiRTTI::NiRTTI

and a virtual GetRTTI() that is `mov eax, <this class's NiRTTI> ; ret`. So the initialisers give
name and base for each NiRTTI object, and a vtable whose slot is such a getter belongs to that class.

Output: build/plan/rtti.tsv      rtti rva, class, base class, initialiser rva
        build/plan/classes.tsv   vtable rva, class, base chain, slots, game-band slots, stored by
        build/plan/rtti.names.tsv   rva<TAB>label for tools/ghidra/apply_names.py (vtables and RTTI objects)
Usage: python tools/plan/rtti.py
"""
import collections, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'pirlib'))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'map'))
import paths, fnmap


def main():
    im = fnmap.Image(paths.TARGET)
    im.build()
    pe, base, text = im.pe, im.pe.imagebase, im.text
    lo = im.lo

    def cstr(va):
        f = pe.r2f(va - base)
        if f is None:
            return None
        e = pe.d.find(b'\0', f, f + 80)
        b = pe.d[f:e]
        return b.decode('ascii', 'replace') if 2 <= len(b) and re.fullmatch(rb'[A-Za-z_][A-Za-z0-9_:<>, ]*', b) else None

    # push imm32|0 ; push imm32(name) ; mov ecx, imm32 ; call rel32      (push 0 may be "6a 00")
    pat = re.compile(rb'(?:\x68(....)|\x6a\x00)\x68(....)\xb9(....)\xe8(....)', re.S)
    cand = collections.defaultdict(list)
    for m in pat.finditer(text):
        name = cstr(struct.unpack('<I', m.group(2))[0])
        if not name:
            continue
        tgt = lo + m.end() + struct.unpack('<i', m.group(4))[0]
        cand[tgt].append((lo + m.start(), struct.unpack('<I', m.group(1))[0] - base if m.group(1) else 0,
                          name, struct.unpack('<I', m.group(3))[0] - base))
    ctor, regs = max(cand.items(), key=lambda kv: len(kv[1]))     # NiRTTI::NiRTTI is the common callee
    rtti = {r: (name, b, site) for site, b, name, r in regs}
    def chain(r):
        out, seen = [], set()
        while r in rtti and r not in seen:
            seen.add(r)
            r = rtti[r][1]
            if r in rtti:
                out.append(rtti[r][0])
        return out

    # getters: mov eax, imm32 ; ret
    getter = {}
    for m in re.finditer(rb'\xb8(....)\xc3', text, re.S):
        r = struct.unpack('<I', m.group(1))[0] - base
        if r in rtti:
            getter[lo + m.start()] = r

    out = os.path.join(paths.BUILD, 'plan')
    os.makedirs(out, exist_ok=True)
    band = None
    vt = []
    p = os.path.join(out, 'vtables.tsv')
    # every vtable in .rdata, not only the game's: runs of code pointers that some code refers to
    rd = [s for s in pe.secs if s.name == '.rdata'][0]
    starts = set(im.order)
    dref = collections.defaultdict(set)
    for s in im.order:
        for k, v in im.fns[s].refs:
            if k == 'a' and rd.va <= v < rd.va + rd.vsize:
                dref[v].add(s)
    owners = {}
    for line in open(os.path.join(paths.LIBMATCH, 'owners.tsv'), encoding='utf-8', errors='replace'):
        if not line.startswith('#'):
            r = line.split('\t')
            owners[int(r[0], 16)] = r[2]
    game = {s for s in im.order if owners.get(s) == 'unclaimed' and s < 0x134a90}
    for a in sorted(dref):
        slots, q = [], a
        while True:
            t = pe.u32(q) - base
            if t in starts and (q == a or q not in dref):
                slots.append(t)
                q += 4
            else:
                break
        if len(slots) >= 2:
            cls = next((getter[t] for t in slots[:4] if t in getter), None)
            vt.append((a, slots, sorted(dref[a]), cls))

    with open(os.path.join(out, 'rtti.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('#rtti\tclass\tbase\tinitialiser\n')
        for r in sorted(rtti):
            name, b, site = rtti[r]
            f.write('%x\t%s\t%s\t%x\n' % (r, name, rtti[b][0] if b in rtti else '', site))
    named = 0
    with open(os.path.join(out, 'classes.tsv'), 'w', encoding='utf-8', newline='\n') as f, \
            open(os.path.join(out, 'rtti.names.tsv'), 'w', encoding='utf-8', newline='\n') as g:
        f.write('#vtable\tclass\tbases\tslots\tgame_slots\tstored_by\tslot_rvas\n')
        g.write('#rva\tsymbol\n')
        for r in sorted(rtti):
            g.write('%x\t%s_RTTI\n' % (r, rtti[r][0]))
        count = collections.Counter()
        for a, slots, stored, cls in vt:
            name = rtti[cls][0] if cls is not None else ''
            if name:
                named += 1
                count[name] += 1
                g.write('%x\t%s_vtbl%s\n' % (a, name, '' if count[name] == 1 else '_%d' % count[name]))
            f.write('%x\t%s\t%s\t%d\t%d\t%s\t%s\n' % (a, name, ' '.join(chain(cls)) if cls is not None else '', len(slots),
                                                    sum(1 for t in slots if t in game), ' '.join('%x' % s for s in stored),
                                                    ' '.join('%x' % t for t in slots)))
    gcls = sorted({rtti[c][0] for a, s, st, c in vt if c is not None and not rtti[c][0].startswith('Ni')})
    gv = [v for v in vt if sum(1 for t in v[1] if t in game) > 0]
    print('NiRTTI constructor at %x: %d classes registered, %d not named Ni*' % (ctor, len(rtti), sum(1 for r in rtti.values() if not r[0].startswith('Ni'))))
    print('vtables %d, named through GetRTTI %d; with game-band slots %d, of those named %d'
          % (len(vt), named, len(gv), sum(1 for v in gv if v[3] is not None)))
    print('non-Ni classes with a vtable (%d): %s' % (len(gcls), ' '.join(gcls)))
    print('non-Ni registered without a vtable found: %s' % ' '.join(sorted({r[0] for r in rtti.values() if not r[0].startswith('Ni')} - set(gcls))))


if __name__ == '__main__':
    main()
