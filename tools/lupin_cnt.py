#!/usr/bin/env python3
"""LPN3 container (.CNT) tool for Lupin III PS2.
  python lupin_cnt.py list    FILE.CNT
  python lupin_cnt.py extract FILE.CNT OUT_FOLDER [filter]
  python lupin_cnt.py replace FILE.CNT NEW.CNT name=file [name=file ...]   (rebuilds the container)
"""
import struct, sys, os
BASE = 8
def read(d):
    assert d[:4] == b'LPN3', 'not an LPN3 container'
    base, n = struct.unpack_from('<II', d, 4)
    offs = struct.unpack_from('<%dI' % n, d, 12)
    recs = []
    for o in offs:
        p = o + base
        typ, size = struct.unpack_from('<II', d, p)
        name = d[p+8:p+0x28].split(b'\0')[0].decode('ascii', 'replace')
        recs.append(dict(type=typ, name=name, raw_name=d[p+8:p+0x28], data=d[p+0x28:p+0x28+size], off=p))
    return recs

def write(recs, orig):
    n = len(recs); out = bytearray(orig[:12 + 4*n])
    pos = 12 + 4*n
    first = struct.unpack_from('<I', orig, 12)[0] + BASE
    out += orig[pos:first]; pos = first
    for i, r in enumerate(recs):
        pad = (first - pos) % 0x40
        out += b'\0' * pad; pos += pad
        struct.pack_into('<I', out, 12 + 4*i, pos - BASE)
        blob = struct.pack('<II', r['type'], len(r['data'])) + r['raw_name'] + r['data']
        out += blob; pos += len(blob)
    out += b'\0' * ((first - pos) % 0x40)
    return bytes(out)

if __name__ == '__main__':
    a = sys.argv
    d = open(a[2], 'rb').read(); recs = read(d)
    if a[1] == 'list':
        for r in recs: print('%-40s type=%d size=%d off=0x%x' % (r['name'], r['type'], len(r['data']), r['off']))
    elif a[1] == 'extract':
        os.makedirs(a[3], exist_ok=True); flt = a[4].lower() if len(a) > 4 else ''
        for r in recs:
            if flt in r['name'].lower(): open(os.path.join(a[3], r['name']), 'wb').write(r['data'])
    elif a[1] == 'replace':
        rep = dict(x.split('=', 1) for x in a[4:])
        for r in recs:
            for k, v in rep.items():
                if r['name'].lower() == k.lower(): r['data'] = open(v, 'rb').read(); print('replaced', r['name'])
        new = write(recs, d); open(a[3], 'wb').write(new)
        print('size %d -> %d (sectors %d -> %d)' % (len(d), len(new), -(-len(d)//2048), -(-len(new)//2048)))
