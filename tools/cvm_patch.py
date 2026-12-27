#!/usr/bin/env python3
"""Patch files inside a CRI .CVM (ISO9660 with a CRI header) IN PLACE, or patch the
CVM directly inside a game ISO. No repacking: each replacement is written over the
old file's own sectors and the size in its directory record is updated, so every
other file keeps its position on the disc. A replacement must fit in the sectors
the original uses (2048 bytes per sector). ALWAYS work on a COPY.

On a stand-alone CVM:
  python3 cvm_patch.py info  DATA.CVM
  python3 cvm_patch.py list  DATA.CVM [filter]
  python3 cvm_patch.py patch DATA.CVM DATA/MENU/ITEM_MSG.DAT ITEM_MSG.DAT [more pairs...]

Directly on a game ISO (2048-byte-sector .iso), no CVM copy needed:
  python3 cvm_patch.py isolist  GAME.ISO DATA.CVM [filter]
  python3 cvm_patch.py isopatch GAME.ISO DATA.CVM DATA/MENU/ITEM_MSG.DAT ITEM_MSG.DAT [more pairs...]
  python3 cvm_patch.py isoextract GAME.ISO DATA.CVM OUT_FOLDER filter [more filters...]

Put an already-patched, same-size DATA.CVM back into an ISO:
  python3 cvm_patch.py isoput GAME.ISO DATA.CVM patched_DATA.CVM
"""
import struct, sys
SEC = 2048

class Off:
    """File wrapper that shifts every position by a fixed offset (CVM inside an ISO)."""
    def __init__(s, f, off): s.f, s.off = f, off
    def seek(s, p, w=0): return s.f.seek(p + s.off)
    def read(s, n=-1): return s.f.read(n)
    def write(s, b): return s.f.write(b)

def find_pvd(f):
    for pos in range(0, 0x80000, SEC):
        f.seek(pos)
        if f.read(8) == b'\x01CD001\x01\x00':          # primary volume descriptor
            return pos
    raise SystemExit('No ISO9660 volume descriptor found - unusual file (encrypted?)')

def root_of(f, pvd):
    f.seek(pvd + 156); r = f.read(34)
    return struct.unpack_from('<I', r, 2)[0], struct.unpack_from('<I', r, 10)[0]

def find_iso_base(f):
    """File offset of ISO sector 0: try the usual guess, then every sector-aligned
    offset, keeping the one where the root directory points at itself."""
    pvd = find_pvd(f); rlba, rsize = root_of(f, pvd)
    for b in [pvd - 16 * SEC] + list(range(0, 0x80000, SEC)):
        if b < 0: continue
        f.seek(b + rlba * SEC); rec = f.read(34)
        if len(rec) == 34 and rec[0] >= 34 and rec[32] == 1 and rec[33] == 0 \
           and struct.unpack_from('<I', rec, 2)[0] == rlba:
            return b
    raise SystemExit('Could not locate the root directory - run "info" and send me the output')

def walk(f, base, lba, size, path, out):
    f.seek(base + lba * SEC); data = f.read(size); pos = 0
    while pos < len(data):
        n = data[pos]
        if n == 0: pos = (pos // SEC + 1) * SEC; continue     # padding to next sector
        rec = data[pos:pos + n]
        elba, esize = struct.unpack_from('<I', rec, 2)[0], struct.unpack_from('<I', rec, 10)[0]
        flags, nlen = rec[25], rec[32]
        name = rec[33:33 + nlen]
        if name not in (b'\x00', b'\x01'):
            name = name.decode('ascii', 'replace').split(';')[0]
            p = path + '/' + name if path else name
            recpos = base + lba * SEC + pos
            if flags & 2: walk(f, base, elba, esize, p, out)
            else: out[p.upper()] = (elba, esize, recpos)
        pos += n

def index(f):
    base = find_iso_base(f); rlba, rsize = root_of(f, find_pvd(f))
    out = {}; walk(f, base, rlba, rsize, '', out)
    return base, out

def norm(p): return p.upper().replace('\\', '/').split(';')[0].strip('/')

def open_cvm_in_iso(iso, name):
    base, files = index(iso); key = norm(name)
    if key not in files: raise SystemExit('%s not found in the ISO' % key)
    lba, size, _ = files[key]
    return Off(iso, base + lba * SEC)

def run(cmd, f, args):
    base, files = index(f)
    if cmd == 'info':
        pvd = find_pvd(f); rlba, rsize = root_of(f, pvd)
        print('volume descriptor at 0x%X, root dir lba=%d size=%d' % (pvd, rlba, rsize))
        print('ISO sector 0 = file offset 0x%X' % base)
        print('files found: %d' % len(files))
        for p in sorted(files)[:15]: print('  ', p)
    elif cmd == 'list':
        flt = args[0].upper() if args else ''
        for p, (l, s, _) in sorted(files.items()):
            if flt in p: print('%-45s lba=%-8d size=%-9d sectors=%d' % (p, l, s, -(-s // SEC)))
    elif cmd == 'extract':
        import os
        out = args[0]; flts = [x.upper() for x in args[1:]]; n = 0
        for p, (l, sz, _) in sorted(files.items()):
            if any(x in p for x in flts):
                dst = os.path.join(out, *p.split('/')); os.makedirs(os.path.dirname(dst), exist_ok=True)
                f.seek(base + l * SEC); open(dst, 'wb').write(f.read(sz)); n += 1
        print('extracted %d files into %s' % (n, out))
    elif cmd == 'patch':
        assert len(args) % 2 == 0, 'give pairs: <path inside CVM> <local file>'
        jobs = []
        for i in range(0, len(args), 2):
            p, local = norm(args[i]), args[i + 1]
            if p not in files:
                near = [k for k in files if k.split('/')[-1] == p.split('/')[-1]]
                raise SystemExit('not in CVM: %s%s' % (p, ('  (same name found at: ' + ', '.join(near) + ')') if near else '  (run: list DATA.CVM %s)' % p.split('/')[-1]))
            lba, size, recpos = files[p]; new = open(local, 'rb').read()
            cap = -(-size // SEC) * SEC
            if len(new) > cap:
                raise SystemExit('%s: new file is %d bytes but only %d fit in its sectors' % (p, len(new), cap))
            jobs.append((p, lba, size, recpos, new))
        for p, lba, size, recpos, new in jobs:   # write only after every file passed the check
            f.seek(base + lba * SEC); f.write(new + b'\x00' * (-(-size // SEC) * SEC - len(new)))
            f.seek(recpos + 10); f.write(struct.pack('<I', len(new)) + struct.pack('>I', len(new)))
            print('patched %s: %d -> %d bytes' % (p, size, len(new)))

def main():
    a = sys.argv
    if len(a) < 3: print(__doc__); return
    cmd = a[1]
    if cmd in ('info', 'list', 'patch', 'extract'):
        with open(a[2], 'r+b') as f: run(cmd, f, a[3:])
    elif cmd in ('isolist', 'isopatch', 'isoextract') and len(a) >= 4:
        with open(a[2], 'r+b') as f: run(cmd[3:], open_cvm_in_iso(f, a[3]), a[4:])
    elif cmd == 'isoget' and len(a) == 5:
        with open(a[2], 'rb') as f:
            base, files = index(f); key = norm(a[3])
            if key not in files: raise SystemExit('%s not found in the ISO' % key)
            lba, size, _ = files[key]; f.seek(base + lba * SEC); open(a[4], 'wb').write(f.read(size))
            print('saved %s (%d bytes) to %s' % (key, size, a[4]))
    elif cmd == 'isoput' and len(a) == 5:
        with open(a[2], 'r+b') as f:
            base, files = index(f); key = norm(a[3])
            if key not in files: raise SystemExit('%s not found in the ISO' % key)
            lba, size, _ = files[key]
            import os
            if os.path.getsize(a[4]) != size:
                raise SystemExit('size differs (ISO has %d, new has %d) - isoput needs the same size' % (size, os.path.getsize(a[4])))
            f.seek(base + lba * SEC)
            with open(a[4], 'rb') as src:
                while True:
                    chunk = src.read(8 << 20)
                    if not chunk: break
                    f.write(chunk)
            print('replaced %s inside the ISO (%d bytes)' % (key, size))
    else: print(__doc__)
if __name__ == '__main__': main()
