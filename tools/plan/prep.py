"""Write what a worker needs for each unit (tools/plan/units.py), in one pass over the Ghidra project.

For every unit in build/plan/functions.tsv, build/prep/<unit>/ gets:

    functions.tsv   rva, size, name, prototype, callers, callees of each function, in address order
    decomp.c        the decompiler's C for every function, each under a header comment with its rva,
                    size, IDA's comment, callers and callees
    asm.txt         the disassembly of every function, with the names of what each instruction refers to
    callees.h       declarations (as the project knows them) of every function the unit calls that is
                    not in the unit, and of every named global it touches: what exists outside it

Workers never open Ghidra (one process at a time can); this is their view of the original.

Usage: python tools/plan/prep.py [unit ...]        default: every unit
"""
import collections, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'pirlib'))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'ghidra'))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'map'))
import paths
from gproj import open_pirates


def main():
    want = set(a for a in sys.argv[1:] if not a.startswith('--'))
    plan = os.path.join(paths.BUILD, 'plan', 'functions.tsv')
    units = collections.OrderedDict()
    for line in open(plan, encoding='utf-8'):
        if not line.startswith('#'):
            rva, size, unit, name = line.rstrip('\n').split('\t')
            if not want or unit in want:
                units.setdefault(unit, []).append(int(rva, 16))
    unit_of = {}
    for line in open(plan, encoding='utf-8'):
        if not line.startswith('#'):
            r = line.rstrip('\n').split('\t')
            unit_of[int(r[0], 16)] = r[2]
    out = os.path.join(paths.BUILD, 'prep')
    t0 = time.time()
    import fnmap, capstone
    im = fnmap.Image(paths.TARGET)
    im.build()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)

    def literal(rva):
        """The text at rva if it is a printable string, or the value if it is a float constant in .rdata."""
        f = im.pe.r2f(rva)
        if f is None:
            return None
        e = im.pe.d.find(b'\0', f, f + 400)
        b = im.pe.d[f:e if e >= 0 else f]
        if len(b) >= 2 and all(32 <= c < 127 or c in (9, 10, 13) for c in b):
            return '"%s"' % b.decode('ascii', 'replace').replace('\n', '\\n').replace('\r', '\\r')[:160]
        return None
    with open_pirates() as (project, prog):
        from ghidra.app.decompiler import DecompInterface, DecompileOptions
        from ghidra.util.task import ConsoleTaskMonitor

        base = int(prog.getImageBase().getOffset())
        space = prog.getAddressFactory().getDefaultAddressSpace()
        fm = prog.getFunctionManager()
        listing = prog.getListing()
        refmgr = prog.getReferenceManager()
        symtab = prog.getSymbolTable()
        mon = ConsoleTaskMonitor()
        di = DecompInterface()
        di.setOptions(DecompileOptions())
        di.openProgram(prog)

        def rva_of(a):
            return int(a.getOffset()) - base

        def label(fn):
            r = rva_of(fn.getEntryPoint())
            u = unit_of.get(r)
            return '%s@%x%s' % (fn.getName(True), r, ('[%s]' % u) if u else '')

        n_fail = 0
        n_extra = [0]
        for unit, rvas in units.items():
            d = os.path.join(out, unit)
            os.makedirs(d, exist_ok=True)
            inside = set(rvas)
            ext_fns, ext_data = {}, {}
            with open(os.path.join(d, 'functions.tsv'), 'w', encoding='utf-8', newline='\n') as ft, \
                    open(os.path.join(d, 'decomp.c'), 'w', encoding='utf-8', newline='\n') as fc, \
                    open(os.path.join(d, 'asm.txt'), 'w', encoding='utf-8', newline='\n') as fa:
                ft.write('#rva\tsize\tname\tprototype\tcallers\tcallees\n')
                for rva in rvas:
                    fn = fm.getFunctionAt(space.getAddress(base + rva))
                    if fn is None:
                        ft.write('%x\t0\t(no function in the project)\t\t\t\n' % rva)
                        n_fail += 1
                        continue
                    callers = sorted({label(c) for c in fn.getCallingFunctions(mon)})
                    called = list(fn.getCalledFunctions(mon))
                    callees = sorted({label(c) for c in called})
                    for c in called:
                        r = rva_of(c.getEntryPoint())
                        if r not in inside:
                            ext_fns[r] = c
                    proto = str(fn.getPrototypeString(True, True))
                    size = int(fn.getBody().getNumAddresses())
                    ft.write('%x\t%d\t%s\t%s\t%s\t%s\n' % (rva, size, fn.getName(True), proto,
                                                           ' '.join(callers), ' '.join(callees)))
                    head = ['// ===== %s  rva %x  size %d' % (fn.getName(True), rva, size)]
                    if fn.getComment():
                        head += ['// ' + l for l in str(fn.getComment()).split('\n')]
                    head.append('// callers (%d): %s' % (len(callers), ', '.join(callers[:30])))
                    head.append('// callees (%d): %s' % (len(callees), ', '.join(callees[:80])))
                    fc.write('\n'.join(head) + '\n')
                    res = di.decompileFunction(fn, 180, mon)
                    if res is not None and res.decompileCompleted():
                        fc.write(str(res.getDecompiledFunction().getC()) + '\n')
                    else:
                        fc.write('// decompile failed: %s\n\n' % (res.getErrorMessage() if res else 'no result'))
                        n_fail += 1
                    fa.write('; ===== %s  rva %x  size %d\n' % (fn.getName(True), rva, size))
                    covered = set()
                    it = listing.getInstructions(fn.getBody(), True)
                    while it.hasNext():
                        ins = it.next()
                        notes = []
                        for ref in refmgr.getReferencesFrom(ins.getAddress()):
                            to = ref.getToAddress()
                            if not to.isMemoryAddress():
                                continue
                            sym = symtab.getPrimarySymbol(to)
                            if sym is None:
                                dat = listing.getDataContaining(to)
                                if dat is not None and dat.getPrimarySymbol() is not None:
                                    nm = '%s+%x' % (dat.getPrimarySymbol().getName(), to.subtract(dat.getAddress()))
                                else:
                                    continue
                            else:
                                nm = str(sym.getName(True))
                            if nm.startswith(('LAB_', 'switchD')):
                                continue
                            lit = literal(rva_of(to)) if nm.startswith(('s_', 'DAT_', 'u_')) or ref.getReferenceType().isData() else None
                            if nm.startswith(('FLOAT_', 'DOUBLE_')) or (lit is None and nm.startswith('DAT_') and to.getOffset() - base < 0x317000
                                                                        and to.getOffset() - base >= 0x2c0000):
                                import struct as _st
                                raw = im.pe.read(rva_of(to), 8)
                                lit = 'float %g / double %g' % (_st.unpack('<f', raw[:4])[0], _st.unpack('<d', raw)[0])
                            notes.append(nm + ((' = ' + lit) if lit else ''))
                            if not ref.getReferenceType().isFlow() and not nm.startswith(('DAT_', 'PTR_', 's_', 'FLOAT_', 'DOUBLE_', 'u_')):
                                dat = listing.getDataContaining(to)
                                if dat is not None and dat.getPrimarySymbol() is not None:
                                    ext_data[rva_of(dat.getAddress())] = dat
                        c = listing.getComment(0, ins.getAddress())   # EOL comment (IDA's)
                        covered.add(rva_of(ins.getAddress()))
                        fa.write('%06x  %-44s%s%s\n' % (rva_of(ins.getAddress()), ins,
                                                        ('  ; ' + ', '.join(notes)) if notes else '',
                                                        ('  // ' + str(c).replace('\n', ' ')) if c else ''))
                    # What the decompiler's function body leaves out: switch-case bodies it did not follow, code
                    # after a call it thinks does not return. The function's real extent is to the next function.
                    f2 = im.fns.get(rva)
                    if f2 is not None:
                        q, first = rva, True
                        for tok in f2.toks:
                            if tok[:1] in (b'T', b'R') and len(tok) == 5:
                                break
                            n = len(tok)
                            if q not in covered:
                                if first:
                                    fa.write('; ---- %s: not in the decompiler\'s body (switch cases, unreached code); '
                                             'plain disassembly, decomp.c does not have it\n' % fn.getName(True))
                                    first = False
                                    n_extra[0] += 1
                                one = next(md.disasm(im.text[q - im.lo:q - im.lo + 16], base + q, 1), None)
                                notes = []
                                dec = im.decode(q)
                                for k, v, _o in (dec[2] if dec else ()):
                                    sym = symtab.getPrimarySymbol(space.getAddress(base + v))
                                    nm = str(sym.getName(True)) if sym is not None else '%x' % v
                                    lit = literal(v) if k == 'a' else None
                                    notes.append(nm + ((' = ' + lit) if lit else ''))
                                fa.write('%06x  %-44s%s\n' % (q, ('%s %s' % (one.mnemonic, one.op_str)).upper() if one else '??',
                                                             ('  ; ' + ', '.join(notes)) if notes else ''))
                            q += n
                    fa.write('\n')
            with open(os.path.join(d, 'callees.h'), 'w', encoding='utf-8', newline='\n') as fh:
                fh.write('// What unit %s uses from outside itself, as the Ghidra project knows it. Generated: a guide,\n'
                         '// not a header to include. [uNNN] is the unit that owns a function.\n\n' % unit)
                for r in sorted(ext_fns):
                    c = ext_fns[r]
                    fh.write('%s;  // %x %s\n' % (c.getPrototypeString(True, True), r, ('[%s]' % unit_of[r]) if r in unit_of else '(library / import)'))
                fh.write('\n')
                for r in sorted(ext_data):
                    dat = ext_data[r]
                    fh.write('extern %s %s;  // %x, %d bytes\n' % (dat.getDataType().getName(), dat.getPrimarySymbol().getName(),
                                                                 r, dat.getLength()))
        di.dispose()
    print('%d units -> %s in %.1f min; %d functions failed; %d functions had code outside the decompiler\'s body'
          % (len(units), out, (time.time() - t0) / 60.0, n_fail, n_extra[0]))


if __name__ == '__main__':
    main()
