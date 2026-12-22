"""Find a static library's code inside the image, byte for byte, and name it.

Non-LTCG objects land in .text verbatim apart from relocation fields, so every code
section of every object in a candidate .lib is searched for in the image with its
relocation sites wildcarded. A section that matches at exactly one address carries its
external symbols with it: that is a name for an address, from the vendor's own library.

    anchor   the longest relocation-free run of the section, located with bytes.find
    verify   the whole section compared at that position, relocation fields skipped
    unique   exactly one position verifies -> names are written
    multi    several verify (identical code, small functions) -> counted, not named

Output: build/libmatch/<tag>.tsv  (rva, size, kind, lib, member, section symbols)
        build/libmatch/<tag>.names.tsv  (rva, symbol) for unique matches

Usage: python tools/libmatch/match.py <tag> <lib-or-dir> [more ...] [--min N]
"""
import collections, glob, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'pirlib'))
import paths
from peimg import PE

RELOC_W = {0x06: 4, 0x07: 4, 0x14: 4, 0x0B: 4, 0x0A: 2, 0x01: 2, 0x02: 2}   # i386 types -> field width


def members(path):
    """-> [(member name, bytes)] of a COFF archive, linker members skipped."""
    d = open(path, 'rb').read()
    if d[:8] != b'!<arch>\n':
        return [(os.path.basename(path), d)]
    out, o, longnames = [], 8, b''
    while o + 60 <= len(d):
        name = d[o:o + 16].rstrip(b' ')
        if d[o + 58:o + 60] != b'`\n':
            print('  %s: bad member header at %#x, rest skipped' % (os.path.basename(path), o))
            break
        size = int(d[o + 48:o + 58].rstrip(b' \0'))
        body = d[o + 60:o + 60 + size]
        o += 60 + size + (size & 1)
        if name in (b'/', b''):
            continue
        if name == b'//':
            longnames = body
            continue
        if name.startswith(b'/') and name[1:].isdigit():
            i = int(name[1:])
            name = longnames[i:longnames.index(b'\0', i)]
        out.append((name.rstrip(b'/').decode('ascii', 'replace'), body))
    return out


def code_sections(obj):
    """-> [(data, [(off, width)], [(value, symbol)])] for each code section of an i386 object."""
    if len(obj) < 20:
        return []
    mach, nsec, _ts, symptr, nsym, optsz, _ch = struct.unpack_from('<HHIIIHH', obj, 0)
    if mach != 0x14c or optsz != 0 or nsec == 0:
        return []                      # import member, /GL object, or something else
    strtab = symptr + 18 * nsym
    syms = collections.defaultdict(list)
    i = 0
    while i < nsym:
        e = symptr + 18 * i
        raw = obj[e:e + 8]
        value, sec, _type, cls, naux = struct.unpack_from('<IhHBB', obj, e + 8)
        if cls == 2 and sec > 0:
            if raw[:4] == b'\0\0\0\0':
                so = strtab + struct.unpack_from('<I', raw, 4)[0]
                nm = obj[so:obj.index(b'\0', so)]
            else:
                nm = raw.rstrip(b'\0')
            syms[sec].append((value, nm.decode('ascii', 'replace')))
        i += 1 + naux
    out = []
    for s in range(nsec):
        h = 20 + 40 * s
        vsz, _va, rawsz, rawptr, relptr, _ln, nrel, _nln, chars = struct.unpack_from('<IIIIIIHHI', obj, h + 8)
        if not chars & 0x20 or rawsz == 0 or rawptr == 0:
            continue
        data = obj[rawptr:rawptr + rawsz]
        rel = []
        for r in range(nrel):
            off, _sym, typ = struct.unpack_from('<IIH', obj, relptr + 10 * r)
            w = RELOC_W.get(typ)
            if w:
                rel.append((off, w))
        out.append((data, sorted(rel), sorted(syms.get(s + 1, []))))
    return out


def runs(n, rel):
    """-> reloc-free (start, end) runs of a section of length n."""
    out, cur = [], 0
    for off, w in rel:
        if off > cur:
            out.append((cur, off))
        cur = max(cur, off + w)
    if cur < n:
        out.append((cur, n))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    minlen = int(sys.argv[sys.argv.index('--min') + 1]) if '--min' in sys.argv else 16
    if '--min' in sys.argv:
        args.remove(str(minlen))
    tag, srcs = args[0], args[1:]
    libs = []
    for s in srcs:
        libs += sorted(glob.glob(os.path.join(s, '*.lib'))) if os.path.isdir(s) else [s]

    pe = PE(paths.EXE)
    tsec = [s for s in pe.secs if s.name == '.text'][0]
    text = pe.d[tsec.rawptr:tsec.rawptr + tsec.rawsize]

    outdir = paths.LIBMATCH
    os.makedirs(outdir, exist_ok=True)
    covered = bytearray(len(text))
    tot = collections.Counter()
    perlib = collections.defaultdict(collections.Counter)
    names = {}
    with open(os.path.join(outdir, tag + '.tsv'), 'w') as f:
        f.write('#rva\tsize\tkind\tlib\tmember\tsymbols\n')
        for lib in libs:
            ln = os.path.basename(lib)
            for mname, body in members(lib):
                for data, rel, syms in code_sections(body):
                    n = len(data)
                    st = perlib[ln]
                    st['sections'] += 1
                    st['bytes'] += n
                    rr = runs(n, rel)
                    if n < minlen or not rr:
                        st['too_small'] += 1
                        continue
                    a0, a1 = max(rr, key=lambda r: r[1] - r[0])
                    if a1 - a0 < 6:
                        st['no_anchor'] += 1
                        continue
                    anchor = data[a0:a1]
                    hits, p = [], text.find(anchor)
                    while p >= 0 and len(hits) < 64:
                        base = p - a0
                        if base >= 0 and base + n <= len(text) and \
                                all(text[base + x:base + y] == data[x:y] for x, y in rr):
                            hits.append(base)
                        p = text.find(anchor, p + 1)
                    if not hits:
                        st['absent'] += 1
                        continue
                    kind = 'unique' if len(hits) == 1 else 'multi'
                    st[kind] += 1
                    st[kind + '_bytes'] += n
                    for b in hits:
                        covered[b:b + n] = b'\x01' * n
                    if kind == 'unique':
                        for v, nm in syms:
                            names.setdefault(tsec.va + hits[0] + v, nm)
                    f.write('%x\t%x\t%s\t%s\t%s\t%s\n'
                            % (tsec.va + hits[0], n, kind, ln, mname,
                               ' '.join('%s+%x' % (nm, v) for v, nm in syms)))
    with open(os.path.join(outdir, tag + '.names.tsv'), 'w') as f:
        f.write('#rva\tsymbol\n')
        for rva in sorted(names):
            f.write('%x\t%s\n' % (rva, names[rva]))

    print('%-28s %8s %8s %8s %8s %10s' % ('lib', 'sections', 'unique', 'multi', 'absent', 'uniq bytes'))
    for ln in sorted(perlib):
        st = perlib[ln]
        if st['unique'] or st['multi']:
            print('%-28s %8d %8d %8d %8d %10d'
                  % (ln, st['sections'], st['unique'], st['multi'], st['absent'], st['unique_bytes']))
        for k, v in st.items():
            tot[k] += v
    print('libs %d (with a match: %d)' % (len(libs), sum(1 for s in perlib.values() if s['unique'] or s['multi'])))
    print('sections %d  unique %d  multi %d  absent %d  too small %d'
          % (tot['sections'], tot['unique'], tot['multi'], tot['absent'], tot['too_small'] + tot['no_anchor']))
    print('.text covered: %d of %d bytes (%.1f%%), %d names'
          % (sum(covered), len(text), 100.0 * sum(covered) / len(text), len(names)))
    print('-> %s' % os.path.join(outdir, tag + '.tsv'))


if __name__ == '__main__':
    main()
