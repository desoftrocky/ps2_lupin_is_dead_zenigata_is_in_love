#!/usr/bin/env python3
"""Minimal TIM2 (.TM2) reader/writer for PS2 textures (4/8-bit indexed, 16/24/32-bit)."""
import struct
from PIL import Image

def _unswizzle_clut(pal):        # PS2 CSM1 order for 256-colour palettes
    if len(pal) != 256: return pal
    out = list(pal)
    for i in range(256):
        b = i & 0x18
        j = i ^ 0x18 if b in (0x08, 0x10) else i
        out[i] = pal[j]
    return out

def _col32(b, i): r, g, bb, a = b[i:i+4]; return (r, g, bb, min(255, a * 2))
def _col16(v): return (((v & 31) * 255) // 31, (((v >> 5) & 31) * 255) // 31, (((v >> 10) & 31) * 255) // 31, 255 if v & 0x8000 else 0)

def read(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'TIM2', 'not TIM2'
    n = struct.unpack_from('<H', d, 6)[0]
    pos = 0x80 if d[5] == 1 else 0x10
    pics = []
    for _ in range(n):
        total, clut_sz, img_sz, hdr_sz, clut_cols, fmt, mip, clut_type, img_type, w, h = struct.unpack_from('<IIIHHBBBBHH', d, pos)
        img = d[pos + hdr_sz: pos + hdr_sz + img_sz]
        clut = d[pos + hdr_sz + img_sz: pos + hdr_sz + img_sz + clut_sz]
        pics.append(dict(pos=pos, total=total, clut_sz=clut_sz, img_sz=img_sz, hdr_sz=hdr_sz, clut_cols=clut_cols,
                         clut_type=clut_type, img_type=img_type, w=w, h=h, img=img, clut=clut))
        pos += total
    return d, pics

def full_alpha(p):
    """Some textures (e.g. the title logo) store alpha as 0-255 instead of the usual PS2 0-128."""
    c = p['clut']; return (p['clut_type'] & 0x3F) == 3 and max(c[3::4][:p['clut_cols']]) > 0x80

def palette(p):
    ct = p['clut_type'] & 0x3F; c = p['clut']; pal = []
    if ct == 3:
        full = full_alpha(p)
        pal = [(c[i*4], c[i*4+1], c[i*4+2], c[i*4+3] if full else min(255, c[i*4+3] * 2)) for i in range(p['clut_cols'])]
    elif ct == 2: pal = [(c[i*3], c[i*3+1], c[i*3+2], 255) for i in range(p['clut_cols'])]
    elif ct == 1: pal = [_col16(struct.unpack_from('<H', c, i * 2)[0]) for i in range(p['clut_cols'])]
    swz = not (p['clut_type'] & 0x80)
    if swz and p['img_type'] == 5 and len(pal) >= 256: pal = _unswizzle_clut(pal[:256]) + pal[256:]
    return pal

def to_image(p):
    w, h, t, img = p['w'], p['h'], p['img_type'], p['img']
    if t == 5:
        pal = palette(p); px = [pal[i] if i < len(pal) else (0, 0, 0, 0) for i in img[:w*h]]
    elif t == 4:
        pal = palette(p); px = []
        for b in img[:w*h//2]: px += [pal[b & 15], pal[b >> 4]]
    elif t == 3: px = [_col32(img, i * 4) for i in range(w * h)]
    elif t == 2: px = [(img[i*3], img[i*3+1], img[i*3+2], 255) for i in range(w * h)]
    elif t == 1: px = [_col16(struct.unpack_from('<H', img, i * 2)[0]) for i in range(w * h)]
    else: raise ValueError('image type %d' % t)
    im = Image.new('RGBA', (w, h)); im.putdata(px); return im

# ------------------------------------------------------------------ writing
def _swizzle_index(i):
    b = i & 0x18
    return i ^ 0x18 if b in (0x08, 0x10) else i

def encode_with_palette(path, img, out_path, pal=None, premult=True):
    """Map an RGBA image onto the ORIGINAL palette (or a given one) and write a new TM2.
    The image must have the same size as the original picture."""
    import numpy as np
    d, pics = read(path); p = pics[0]
    w, h = p['w'], p['h']
    img = img.convert('RGBA')
    assert img.size == (w, h), 'size %s != %dx%d' % (img.size, w, h)
    pal = pal or palette(p)
    P = np.array(pal, dtype=float); X = np.array(img, dtype=float).reshape(-1, 4)
    if premult:
        P2 = np.concatenate([P[:, :3] * P[:, 3:4] / 255, P[:, 3:4]], 1)
        X2 = np.concatenate([X[:, :3] * X[:, 3:4] / 255, X[:, 3:4]], 1)
    else: P2, X2 = P, X
    idx = np.empty(len(X2), dtype=np.int64)
    for s in range(0, len(X2), 8192):
        dd = ((X2[s:s+8192, None, :] - P2[None, :, :]) ** 2).sum(2) * 1000 + ((X[s:s+8192, None, :] - P[None, :, :]) ** 2).sum(2); idx[s:s+8192] = dd.argmin(1)
    out = bytearray(d)
    base = p['pos'] + p['hdr_sz']
    if p['img_type'] == 4:
        data = bytes((idx[i] & 15) | ((idx[i + 1] & 15) << 4) for i in range(0, len(idx), 2))
    elif p['img_type'] == 5:
        data = bytes(int(v) for v in idx)
    else: raise ValueError('only 4/8-bit')
    out[base:base + len(data)] = data
    open(out_path, 'wb').write(out)
    return idx

def encode_new_palette(path, img, out_path, colors=None):
    """Quantize the image to a NEW palette (16 or 256 colours) and write it into the TM2."""
    import numpy as np
    d, pics = read(path); p = pics[0]
    n = 16 if p['img_type'] == 4 else 256
    img = img.convert('RGBA')
    q = img.quantize(colors=n, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pl = q.getpalette('RGBA')[:n * 4]; pl += [0] * (n * 4 - len(pl))
    pal = [tuple(pl[i*4:i*4+4]) for i in range(n)]
    idx = np.array(q, dtype=np.int64).reshape(-1)
    out = bytearray(d); base = p['pos'] + p['hdr_sz']
    if p['img_type'] == 4: data = bytes((idx[i] & 15) | ((idx[i + 1] & 15) << 4) for i in range(0, len(idx), 2))
    else: data = bytes(int(v) for v in idx)
    out[base:base + len(data)] = data
    full = full_alpha(p)
    cl = bytearray(p['clut_sz']); swz = not (p['clut_type'] & 0x80) and n == 256
    for i, (r, g, b, a) in enumerate(pal):
        j = _swizzle_index(i) if swz else i
        cl[j*4:j*4+4] = bytes((r, g, b, a if full else (a * 128 + 127) // 255))
    cb = base + p['img_sz']; out[cb:cb + len(cl)] = cl
    open(out_path, 'wb').write(out)
