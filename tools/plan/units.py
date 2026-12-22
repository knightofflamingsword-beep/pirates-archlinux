"""Cut the game band into units: one source file, one worker each.

The original's 161 translation units cannot be recovered (LEDGER, Open 10), but LTCG keeps
functions of one object together and objects in link order, so neighbours in the image are
neighbours in the source. A unit is a contiguous address range of game functions, cut where
the fewest local relations cross:

    relations   a call between two game functions, two functions using the same datum, two
                functions in the same vtable, or a function storing a vtable and its slots,
                when the functions are at most SPAN apart in address order
    cut         walking in address order, once a unit holds MIN bytes the cut goes at the
                position with the fewest crossing relations before it reaches MAX
    giants      a function of GIANT bytes or more is a unit of its own

Output: build/plan/units.tsv (unit, start rva, end rva, bytes, functions, crossing relations
at its end, vtables, names it contains, strings it references), build/plan/functions.tsv
(rva, size, unit, name) and build/plan/vtables.tsv (rva, slots, stored by, slot rvas).

Usage: python tools/plan/units.py [--min KB] [--max KB]
"""
import collections, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'pirlib'))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'map'))
import paths, fnmap

SPAN = 60
GIANT = 9000


def arg(name, default):
    return int(float(sys.argv[sys.argv.index(name) + 1]) * 1024) if name in sys.argv else default


def main():
    MIN, MAX = arg('--min', 5 * 1024), arg('--max', 12 * 1024)
    im = fnmap.Image(paths.TARGET)
    im.build()
    pe, base = im.pe, im.pe.imagebase
    owners = {}
    names = {}
    for line in open(os.path.join(paths.LIBMATCH, 'owners.tsv'), encoding='utf-8', errors='replace'):
        if not line.startswith('#'):
            r = line.rstrip('\n').split('\t')
            owners[int(r[0], 16)] = r[2]
            names[int(r[0], 16)] = r[3]
    lib = sorted(e for e, o in owners.items() if o not in ('unclaimed', 'thunk'))
    allf = sorted(owners)
    libset = set(lib)
    band = next(allf[i] for i in range(len(allf) - 40)
                if allf[i] in libset and sum(1 for x in allf[i:i + 40] if x in libset) >= 36)
    fns = [s for s in im.order if s < band and owners.get(s, 'unclaimed') == 'unclaimed' and im.fns[s].toks]
    idx = {s: i for i, s in enumerate(fns)}
    size = {s: im.fns[s].size for s in fns}

    # vtables: runs of code pointers in .rdata that code refers to
    rd = [s for s in pe.secs if s.name == '.rdata'][0]
    starts = set(im.order)
    dref = collections.defaultdict(set)
    for s in fns:
        for k, v in im.fns[s].refs:
            if k == 'a' and v >= rd.va:
                dref[v].add(s)
    vtables = []
    for a in sorted(v for v in dref if rd.va <= v < rd.va + rd.vsize):
        slots, p = [], a
        while True:
            t = pe.u32(p) - base
            if t in starts and (p == a or p not in dref):
                slots.append(t)
                p += 4
            else:
                break
        if len(slots) >= 2 and any(t in idx for t in slots):
            vtables.append((a, slots, sorted(dref[a])))

    # strings a function refers to
    def cstr(rva):
        f = pe.r2f(rva)
        if f is None:
            return None
        e = pe.d.find(b'\0', f, f + 120)
        b = pe.d[f:e if e >= 0 else f]
        return b.decode('ascii', 'replace') if len(b) >= 5 and all(32 <= c < 127 for c in b) else None

    cross = [0] * (len(fns) + 2)

    def relate(group):
        ii = sorted({idx[s] for s in group if s in idx})
        for a, b in zip(ii, ii[1:]):
            if b - a <= SPAN:
                cross[a + 1] += 1
                cross[b + 1] -= 1

    for s in fns:
        relate([s] + [v for k, v in im.fns[s].refs if k == 'c'])
    for v, users in dref.items():
        if not (rd.va <= v < rd.va + rd.vsize):
            relate(users)
    for a, slots, stored in vtables:
        relate(list(slots) + list(stored))
    acc, at = 0, [0] * (len(fns) + 1)
    for i in range(1, len(fns) + 1):
        acc += cross[i]
        at[i] = acc                                   # relations crossing the gap before function i

    units, cur, cur_bytes, i = [], [], 0, 0
    while i < len(fns):
        s = fns[i]
        if size[s] >= GIANT:
            if cur:
                units.append(cur)
            units.append([s])
            cur, cur_bytes = [], 0
            i += 1
            continue
        cur.append(s)
        cur_bytes += size[s]
        i += 1
        if cur_bytes >= MIN:
            # look ahead for the cheapest gap before MAX (or a giant)
            best, bj, b, j = at[i], i, cur_bytes, i
            while j < len(fns) and size[fns[j]] < GIANT and b + size[fns[j]] <= MAX:
                b += size[fns[j]]
                j += 1
                if j < len(fns) and at[j] < best:
                    best, bj = at[j], j
            cur.extend(fns[i:bj])
            i = bj
            units.append(cur)
            cur, cur_bytes = [], 0
    if cur:
        units.append(cur)

    out = os.path.join(paths.BUILD, 'plan')
    os.makedirs(out, exist_ok=True)
    vt_of = collections.defaultdict(set)
    for a, slots, stored in vtables:
        for s in list(slots) + list(stored):
            if s in idx:
                vt_of[s].add(a)
    with open(os.path.join(out, 'vtables.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('#rva\tslots\tstored_by\tslot_rvas\n')
        for a, slots, stored in vtables:
            f.write('%x\t%d\t%s\t%s\n' % (a, len(slots), ' '.join('%x' % s for s in stored), ' '.join('%x' % s for s in slots)))
    with open(os.path.join(out, 'functions.tsv'), 'w', encoding='utf-8', newline='\n') as f, \
            open(os.path.join(out, 'units.tsv'), 'w', encoding='utf-8', newline='\n') as g:
        f.write('#rva\tsize\tunit\tname\n')
        g.write('#unit\tstart\tend\tbytes\tfunctions\tcross_at_end\tvtables\tnames\tstrings\n')
        for n, u in enumerate(units):
            uid = 'u%03d' % n
            for s in u:
                f.write('%x\t%d\t%s\t%s\n' % (s, size[s], uid, names.get(s, '')))
            nm = [names[s] for s in u if s in names and not names[s].startswith(('FUN_', 'thunk_', 'sub_'))]
            vts = sorted({a for s in u for a in vt_of.get(s, ())})
            strs = []
            for s in u:
                for k, v in im.fns[s].refs:
                    if k == 'a':
                        t = cstr(v)
                        if t and t not in strs:
                            strs.append(t)
            end = idx[u[-1]] + 1
            g.write('%s\t%x\t%x\t%d\t%d\t%d\t%s\t%s\t%s\n'
                    % (uid, u[0], im.fns[u[-1]].e, sum(size[s] for s in u), len(u), at[end] if end < len(fns) else 0,
                       ' '.join('%x' % a for a in vts), ' '.join(nm[:25]), ' | '.join(x[:40] for x in strs[:12])))
    sz = sorted(sum(size[s] for s in u) for u in units)
    print('game functions %d, %d bytes; vtables %d' % (len(fns), sum(size.values()), len(vtables)))
    print('units %d: bytes min %d, median %d, max %d; single-function giants %d'
          % (len(units), sz[0], sz[len(sz) // 2], sz[-1], sum(1 for u in units if len(u) == 1 and size[u[0]] >= GIANT)))
    ends = [at[idx[u[-1]] + 1] for u in units[:-1]]
    print('relations crossing a unit boundary: total %d, median %d, clean cuts (0) %d of %d'
          % (sum(ends), sorted(ends)[len(ends) // 2], sum(1 for e in ends if e == 0), len(ends)))
    print('-> %s' % out)


if __name__ == '__main__':
    main()
