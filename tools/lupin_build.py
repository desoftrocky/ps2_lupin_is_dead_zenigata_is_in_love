#!/usr/bin/env python3
"""Build the English ISO of Lupin Sansei - Lupin ni wa Shi o, Zenigata ni wa Koi o (SLPS-25740).

  python lupin_build.py ISO_JEPANG_ASLI.iso ISO_HASIL.iso FOLDER_PATCH [--skip elf,font,meb,tm2,cnt]

  --skip  leaves those parts Japanese (for finding which part causes a problem):
          elf = the ELF, font = 45FONT00/02.BIN, meb = stand-alone MEB files,
          tm2 = images/movies in patch/TM2, cnt = the copies inside the .CNT area packs
  --skip-files A.CNT,B.CNT  leaves only those area packs Japanese

FOLDER_PATCH contains:  MEB/*.MEB (translated), TM2/*.TM2 + *.BIN (images, optional), 45FONT00.BIN, 45FONT02.BIN, SLPS_257.40
What it does:
  1. copies the original ISO to ISO_HASIL.iso (the original is never touched)
  2. replaces the ELF, the fonts and every translated MEB inside LUPIN3.CVM
  3. opens every .CNT area pack in LUPIN3.CVM and replaces the MEB copies inside them
  4. a file that no longer fits in its old sectors is written at the end of LUPIN3.CVM
     (the CVM is enlarged, SYSTEM.CNF is moved behind it and all sizes are updated)
"""
import os, sys, struct, shutil
SEC = 2048
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import lupin_cnt

# ------------------------------------------------------------------ ISO9660 helpers
def find_pvd(f, start=0):
    for pos in range(start, start + 0x80000, SEC):
        f.seek(pos)
        if f.read(8) == b'\x01CD001\x01\x00': return pos
    raise SystemExit('no ISO9660 volume descriptor')

def root_of(f, pvd):
    f.seek(pvd + 156); r = f.read(34)
    return struct.unpack_from('<I', r, 2)[0], struct.unpack_from('<I', r, 10)[0]

def find_base(f, start=0):
    pvd = find_pvd(f, start); rlba, _ = root_of(f, pvd)
    for b in [pvd - 16 * SEC] + list(range(start, start + 0x80000, SEC)):
        if b < start: continue
        f.seek(b + rlba * SEC); rec = f.read(34)
        if len(rec) == 34 and rec[0] >= 34 and rec[32] == 1 and struct.unpack_from('<I', rec, 2)[0] == rlba:
            return b, pvd
    raise SystemExit('root directory not found')

def walk(f, base, lba, size, path, out):
    f.seek(base + lba * SEC); data = f.read(size); pos = 0
    while pos < len(data):
        n = data[pos]
        if n == 0: pos = (pos // SEC + 1) * SEC; continue
        rec = data[pos:pos + n]
        elba, esize = struct.unpack_from('<I', rec, 2)[0], struct.unpack_from('<I', rec, 10)[0]
        flags, nlen = rec[25], rec[32]; name = rec[33:33 + nlen]
        if name not in (b'\x00', b'\x01'):
            p = (path + '/' if path else '') + name.decode('ascii', 'replace').split(';')[0]
            if flags & 2: walk(f, base, elba, esize, p, out)
            else: out[p.upper()] = [elba, esize, base + lba * SEC + pos]
        pos += n

def index(f, start=0):
    base, pvd = find_base(f, start); rlba, rsize = root_of(f, pvd); out = {}
    walk(f, base, rlba, rsize, '', out)
    return base, pvd, out

def set_record(f, recpos, lba=None, size=None):
    if lba is not None:
        f.seek(recpos + 2); f.write(struct.pack('<I', lba) + struct.pack('>I', lba))
    if size is not None:
        f.seek(recpos + 10); f.write(struct.pack('<I', size) + struct.pack('>I', size))

def set_volume_size(f, pvd, sectors):
    f.seek(pvd + 80); f.write(struct.pack('<I', sectors) + struct.pack('>I', sectors))

# ------------------------------------------------------------------ main
SKIPFILES = set()
def main(src_iso, out_iso, pdir, skip=()):
    if skip: print('SKIPPED (left Japanese):', ', '.join(sorted(skip)))
    print('copying %s -> %s ...' % (src_iso, out_iso))
    shutil.copyfile(src_iso, out_iso)
    src = open(src_iso, 'rb'); f = open(out_iso, 'r+b')
    _, ipvd, root = index(f)
    cvm_lba, cvm_size, cvm_rec = root['LUPIN3.CVM']
    cvm_off = cvm_lba * SEC
    cbase, cpvd, files = index(f, cvm_off)          # cbase = absolute offset of CVM sector 0
    assert (cbase - cvm_off) % SEC == 0
    cvm_end = cvm_lba + -(-cvm_size // SEC)         # first ISO sector after the CVM
    tail = {k: v for k, v in root.items() if v[0] >= cvm_end}     # e.g. SYSTEM.CNF
    append_at = [cvm_end]                            # next free ISO sector for appended files
    log = {'inplace': 0, 'appended': 0}

    orig = {k: tuple(v) for k, v in files.items()}   # positions in the ORIGINAL iso
    def read_inner(name):
        lba, size, _ = orig[name]; src.seek(cbase + lba * SEC); return src.read(size)

    def put_inner(name, data):
        lba, size, rec = files[name]
        cap = -(-size // SEC) * SEC
        if len(data) <= cap:
            f.seek(cbase + lba * SEC); f.write(data + b'\0' * (cap - len(data)))
            set_record(f, rec, size=len(data)); log['inplace'] += 1
        else:
            pos = append_at[0]
            f.seek(pos * SEC); f.write(data + b'\0' * (-len(data) % SEC))
            new_lba = (pos * SEC - cbase) // SEC
            set_record(f, rec, lba=new_lba, size=len(data))
            files[name][0] = new_lba
            append_at[0] = pos + -(-len(data) // SEC); log['appended'] += 1
            print('   %s moved to the end of the CVM (%d bytes)' % (name, len(data)))
        files[name][1] = len(data)

    # 1. ELF (same size, ISO root)
    if 'elf' not in skip:
        elf = open(os.path.join(pdir, 'SLPS_257.40'), 'rb').read()
        lba, size, rec = root['SLPS_257.40']
        assert len(elf) == size, 'ELF size differs'
        f.seek(lba * SEC); f.write(elf); print('ELF patched')
    tail_data = {}                                   # files behind the CVM, saved before anything is appended
    for k, (tl, ts, tr) in tail.items():
        f.seek(tl * SEC); tail_data[k] = f.read(ts)
    # 2. fonts
    if 'font' not in skip:
        for fn in ('45FONT00.BIN', '45FONT02.BIN'):
            put_inner(fn, open(os.path.join(pdir, fn), 'rb').read())
        print('fonts patched')
    # 3. stand-alone MEB
    mdir = os.path.join(pdir, 'MEB'); orig2new = {}
    for fn in sorted(os.listdir(mdir)):
        if not fn.upper().endswith('.MEB'): continue
        if 'meb' in skip and 'cnt' in skip: continue
        if fn.upper() not in files: print('   skipped (not in CVM):', fn); continue
        new = open(os.path.join(mdir, fn), 'rb').read(); old = read_inner(fn.upper())
        if new[:7] == b'NEXTECH':                    # a real PS2 freezes on text that is not 4-byte aligned
            cnt = struct.unpack_from('<I', new, 0x14)[0]
            if len(new) % 4 or any(struct.unpack_from('<I', new, 0x18 + 4*i)[0] % 4 for i in range(cnt)):
                raise SystemExit('%s is not 4-byte aligned - it would freeze a real PS2; ask for a fixed file' % fn)
        if new != old:
            orig2new[old] = new
            if 'meb' not in skip: put_inner(fn.upper(), new)
    print('%d MEB files %s' % (len(orig2new), 'translated (stand-alone copies skipped)' if 'meb' in skip else 'patched'))
    # 3b. images (TM2) - optional folder patch/TM2
    tdir = os.path.join(pdir, 'TM2'); ntm2 = 0
    if os.path.isdir(tdir) and 'tm2' not in skip:
        for fn in sorted(os.listdir(tdir)):
            if not fn.upper().endswith(('.TM2', '.BIN', '.SFD')): continue
            if fn.upper() not in files: print('   skipped (not in CVM):', fn); continue
            new = open(os.path.join(tdir, fn), 'rb').read(); old = read_inner(fn.upper())
            if new != old:
                orig2new[old] = new; put_inner(fn.upper(), new); ntm2 += 1
    print('%d images/movies patched (TM2/BIN/SFD)' % ntm2)
    # 4. MEB copies inside the .CNT area packs
    cnt_done, unmatched = 0, set()
    for name in sorted(n for n in files if n.endswith('.CNT') and 'cnt' not in skip and n.upper() not in SKIPFILES):
        data = read_inner(name)
        if data[:4] != b'LPN3': continue
        recs = lupin_cnt.read(data); changed = False
        for r in recs:
            if r['data'] in orig2new: r['data'] = orig2new[r['data']]; changed = True
            elif r['name'].lower().endswith('.meb'): unmatched.add('%s:%s' % (name, r['name']))
        if changed:
            put_inner(name, lupin_cnt.write(recs, data)); cnt_done += 1
    print('%d CNT area packs patched (MEB + TM2 copies)' % cnt_done)
    if unmatched:
        print('MEB inside CNT without translation (unchanged): %d' % len(unmatched))
        for u in sorted(unmatched)[:20]: print('   ', u)
    # 5. grow the CVM if needed and move the files that followed it
    if append_at[0] > cvm_end:
        new_cvm_sectors = append_at[0] - cvm_lba
        old_inner = (cvm_off + cvm_size - cbase) // SEC
        set_record(f, cvm_rec, size=new_cvm_sectors * SEC)
        set_volume_size(f, cpvd, (append_at[0] * SEC - cbase) // SEC)
        # CRI header: update copies of the old CVM size (bytes, both endians, 32/64 bit)
        f.seek(cvm_off); hdr = bytearray(f.read(cbase - cvm_off)); fixes = 0
        for fmt in ('>Q', '<Q', '>I', '<I'):
            old = struct.pack(fmt, cvm_size); new = struct.pack(fmt, new_cvm_sectors * SEC)
            i = hdr.find(old)
            while i >= 0 and i < 0x800:
                hdr[i:i+len(old)] = new; fixes += 1; i = hdr.find(old, i + 1)
        f.seek(cvm_off); f.write(hdr)
        print('CVM enlarged: %d -> %d bytes (CRI header fields updated: %d)' % (cvm_size, new_cvm_sectors * SEC, fixes))
        pos = append_at[0]
        for k, d in tail_data.items():
            f.seek(pos * SEC); f.write(d + b'\0' * (-len(d) % SEC))
            set_record(f, tail[k][2], lba=pos); pos += max(1, -(-len(d) // SEC))
            print('%s moved behind the CVM' % k)
        end = max(pos, os.path.getsize(src_iso) // SEC)
        f.truncate(end * SEC); set_volume_size(f, ipvd, end)
    f.close(); src.close()
    print('done: %d files in place, %d moved to the end' % (log['inplace'], log['appended']))

if __name__ == '__main__':
    a = sys.argv[1:]; skip = set()
    if '--skip' in a:
        i = a.index('--skip'); skip = {x.strip().lower() for x in a[i + 1].split(',') if x.strip()}; del a[i:i + 2]
        bad = skip - {'elf', 'font', 'meb', 'tm2', 'cnt'}
        if bad: print('unknown --skip part(s):', ', '.join(bad)); sys.exit(1)
    if '--skip-files' in a:
        i = a.index('--skip-files'); SKIPFILES.update(x.strip().upper() for x in a[i + 1].split(',') if x.strip()); del a[i:i + 2]
        print('left Japanese:', ', '.join(sorted(SKIPFILES)))
    if len(a) != 3: print(__doc__); sys.exit(1)
    main(*a, skip=skip)
