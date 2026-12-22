"""Minimal PE32 reader, as a library. The delinker's view of the target."""
import struct, collections

Sec = collections.namedtuple('Sec', 'name va vsize rawptr rawsize chars')


class PE:
    def __init__(self, path):
        self.path = path
        d = self.d = open(path, 'rb').read()
        e = self.e = struct.unpack_from('<I', d, 0x3c)[0]
        assert d[e:e+4] == b'PE\0\0'
        self.machine, self.nsec, self.timestamp = struct.unpack_from('<HHI', d, e + 4)
        self.optsz, self.chars = struct.unpack_from('<HH', d, e + 20)
        o = self.opt = e + 24
        self.magic, = struct.unpack_from('<H', d, o)
        assert self.magic == 0x10b, 'PE32 only'
        self.entry, = struct.unpack_from('<I', d, o + 16)
        self.imagebase, = struct.unpack_from('<I', d, o + 28)
        self.secalign, self.filealign = struct.unpack_from('<II', d, o + 32)
        self.sizeofimage, self.sizeofheaders = struct.unpack_from('<II', d, o + 56)
        self.checksum, = struct.unpack_from('<I', d, o + 64)
        self.dllchars, = struct.unpack_from('<H', d, o + 70)
        self.ndd, = struct.unpack_from('<I', d, o + 92)
        self.dd = [struct.unpack_from('<II', d, o + 96 + 8 * i) for i in range(self.ndd)]
        so = e + 24 + self.optsz
        self.secs = []
        for i in range(self.nsec):
            n = d[so:so+8].rstrip(b'\0').decode('ascii', 'replace')
            vs, va, rs, rp = struct.unpack_from('<IIII', d, so + 8)
            ch, = struct.unpack_from('<I', d, so + 36)
            self.secs.append(Sec(n, va, vs, rp, rs, ch))
            so += 40

    def sec_of(self, rva):
        for s in self.secs:
            if s.va <= rva < s.va + max(s.vsize, s.rawsize):
                return s
        return None

    def r2f(self, rva):
        s = self.sec_of(rva)
        if s is None or rva - s.va >= s.rawsize:
            return None
        return s.rawptr + (rva - s.va)

    def read(self, rva, n):
        f = self.r2f(rva)
        return self.d[f:f+n] if f is not None else b'\0' * n

    def u32(self, rva):
        return struct.unpack_from('<I', self.read(rva, 4), 0)[0]

    def relocs(self):
        """-> sorted [rva] of every HIGHLOW base relocation. Ground truth for DIR32."""
        rva, size = self.dd[5]
        out, types = [], collections.Counter()
        o = self.r2f(rva)
        end = o + size
        while o < end:
            page, blk = struct.unpack_from('<II', self.d, o)
            if blk < 8:
                break
            for i in range((blk - 8) // 2):
                w, = struct.unpack_from('<H', self.d, o + 8 + 2 * i)
                t, off = w >> 12, w & 0xfff
                types[t] += 1
                if t == 3:
                    out.append(page + off)
            o += blk
        self.reloc_types = types
        out.sort()
        return out

    def imports(self):
        """-> [(dllname, iat_rva, [(hint/ord, name, slot_rva)])]"""
        rva, size = self.dd[1]
        o = self.r2f(rva)
        out = []
        while True:
            oft, ts, fc, nm, first = struct.unpack_from('<IIIII', self.d, o)
            if not (oft or nm or first):
                break
            name = self.cstr(nm)
            ents, t = [], self.r2f(oft or first)
            slot = first
            while True:
                v, = struct.unpack_from('<I', self.d, t)
                if not v:
                    break
                if v & 0x80000000:
                    ents.append((v & 0xffff, None, slot))
                else:
                    ents.append((struct.unpack_from('<H', self.read(v, 2), 0)[0],
                                 self.cstr(v + 2), slot))
                t += 4
                slot += 4
            out.append((name, first, ents))
            o += 20
        return out

    def cstr(self, rva):
        f = self.r2f(rva)
        end = self.d.index(b'\0', f)
        return self.d[f:end].decode('ascii', 'replace')
