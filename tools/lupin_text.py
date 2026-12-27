#!/usr/bin/env python3
"""Lupin III - Lupin ni wa Shi o, Zenigata ni wa Koi o (SLPS-25740) MEB text tool.

  python lupin_text.py dump   FILE.MEB [FILE.txt]            MEB -> editable text (UTF-8)
  python lupin_text.py build  ORIGINAL.MEB FILE.txt NEW.MEB  text -> new MEB (original is the template)
  python lupin_text.py check  FILE.MEB                       round trip test (must say identical)
  python lupin_text.py dumpall FOLDER_WITH_MEB OUT_FOLDER
  python lupin_text.py buildall FOLDER_WITH_MEB TXT_FOLDER OUT_FOLDER

Text format:
  #### 003            <- entry number
  {C:4}Lupin          <- text of the entry (several lines = several lines in game)
  {C:0} Hello!{6E6}
  ---- 2              <- an entry can have several pages (tutorials); keep these lines
  ...
Translate only the readable text. Keep every {...} tag and every '####' / '----' line.
{C:n} = colour/style (n=4 name, 0 normal).  {6E6} = end of a page.  {6E9} = one answer choice.
{=n} = raw value (button icons, branch data) - never change.
Width and line count of a changed page are recalculated automatically.
"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lupin_meb import TABLE, HALFWIDTH, FULLWIDTH

REV = {}
for k, v in sorted(TABLE.items(), reverse=True): REV[v] = k     # lowest code wins for duplicates
ASCII = {'?': '？', '.': '．', ':': '：', ';': '；', '%': '％', '&': '＆', '/': '／', '(': '（',
         ')': '）', '+': '＋', '~': '～', '...': '…'}
NEWGLYPH = {}
for _k in range(262, 350): REV[TABLE[_k]] = _k                  # ported Italian Latin glyphs
NARROW_SPACE = 266
for _k, _c in HALFWIDTH.items(): REV[_c] = _k; REV[FULLWIDTH[_c]] = _k     # ？ and ? are the same glyph now
ASCII = {}                                              # narrow space glyph (6 px)
SPACE, NL, PAGE, END = 0x6E4, 0x6E5, 0x6E6, 0x6EC
ARGS = {0x6E7: 1, 0x6EB: 1, 0x6EF: 2, 0xFF00: 15, 0xFF01: 1, 0xFFFF: 1}

# ---------------------------------------------------------------- file layout
def u16s(b): return [struct.unpack_from('<H', b, i)[0] for i in range(0, len(b) - 1, 2)]

def split_pages(e, small=False):
    """entry -> list of page byte strings, header = count, hdrlen, offsets of pages 2..n"""
    if small:
        n, hl = struct.unpack_from('<HH', e, 0); offs = [hl] + list(struct.unpack_from('<%dH' % (n-1), e, 4))
    else:
        n, hl = struct.unpack_from('<II', e, 0); offs = [hl] + list(struct.unpack_from('<%dI' % (n-1), e, 8))
    return [e[a:b] for a, b in zip(offs, offs[1:] + [len(e)])]

def join_pages(pages, small=False):
    n = len(pages); fmt = '<H' if small else '<I'; sz = 2 if small else 4
    hl = 2 * sz + sz * (n - 1)
    hdr = struct.pack(fmt, n) + struct.pack(fmt, hl); pos = hl
    for p in pages[:-1]:
        pos += len(p); hdr += struct.pack(fmt, pos)
    return hdr + b''.join(pages)

def read_meb(d):
    """returns (kind, header_bytes, entries[list of pages])"""
    if d[:7] == b'NEXTECH':
        cnt = struct.unpack_from('<I', d, 0x14)[0]
        offs = [struct.unpack_from('<I', d, 0x18 + 4*i)[0] + 0x14 for i in range(cnt)]
        srt = sorted(set(offs)) + [len(d)]
        end = {a: b for a, b in zip(srt, srt[1:])}           # entries may share data (dedupe)
        return 'big', d[:min(offs) if offs else 0x18], [split_pages(d[a:end[a]]) for a in offs]
    return 'small', b'', [split_pages(d, small=True)]           # e.g. 45SMES.MEB

def write_meb(kind, head, ents):
    if kind == 'small': return join_pages(ents[0], small=True)
    blobs = [join_pages(p) for p in ents]
    out = bytearray(head); pos = len(head); body = []; seen = {}
    for i, b in enumerate(blobs):
        key = b.rstrip(b'\0')
        if DEDUPE and key in seen:                      # identical entry: share the same data
            struct.pack_into('<I', out, 0x18 + 4*i, seen[key] - 0x14); continue
        seen[key] = pos
        struct.pack_into('<I', out, 0x18 + 4*i, pos - 0x14); pos += len(b); body.append(b)
    return bytes(out) + b''.join(body)

DEDUPE = True   # share identical entries: smaller files, verified safe on a real PS2

def page_parts(p, kind):
    """page -> (record header, text bytes incl. terminator, tail bytes)"""
    if kind == 'small': hl = 0
    else: hl = 0xF4 if p[0xF4:0xF8] != b'\0\0\0\0' else 0x118
    v = u16s(p[hl:]); end = len(v)
    for i, x in enumerate(v):
        if x == END: end = i + 1; break
    else:
        last = max([i for i, x in enumerate(v) if x == PAGE] or [len(v) - 1]); end = last + 1
    return p[:hl], p[hl:hl + 2*end], p[hl + 2*end:]

# ---------------------------------------------------------------- text <-> codes
def to_text(b):
    vals = u16s(b)
    if vals and vals[-1] == END: vals = vals[:-1]
    s, i = [], 0
    if 0x6EF in vals and 0x6E7 in vals:               # choice entry: raw branch header
        k = vals.index(0x6E7); s += ['{%X}' % v if v >= 0x6E4 else '{=%d}' % v for v in vals[:k]]; i = k
    while i < len(vals):
        v = vals[i]; i += 1
        if v == SPACE: s.append(' ')
        elif v == NL: s.append('\n')
        elif v == 0x6E7 and i < len(vals): s.append('{C:%d}' % vals[i]); i += 1
        elif v >= 0x6E4:
            s.append('{%X}' % v)
            for _ in range(ARGS.get(v, 0)):
                if i < len(vals): s.append('{=%d}' % vals[i]); i += 1
        elif v in TABLE: s.append(TABLE[v])
        else: s.append('{=%d}' % v)
    return ''.join(s)

def from_text(t, had_end):
    vals, i, width, lines, cur = [], 0, 0, 1, 0
    started = not ('{C:' in t and '{6EF}' in t)
    while i < len(t):
        ch = t[i]
        if ch == '{':
            j = t.index('}', i); tag = t[i+1:j]; i = j + 1
            if tag.startswith('C:'): vals += [0x6E7, int(tag[2:])]; started = True
            elif tag.startswith('='):
                vals.append(int(tag[1:]))
                if 429 <= vals[-1] <= 440 and started: cur += 1
            else:
                vals.append(int(tag, 16))
                if vals[-1] == 0x6E9: cur += 2
            continue
        i += 1
        if ch == '\n': vals.append(NL); lines += 1; width = max(width, cur); cur = 0; continue
        if ch == ' ':
            line_start = not vals or vals[-1] in (NL, 0x6E7) or (len(vals) > 1 and vals[-2] == 0x6E7) \
                         or all(v == SPACE for v in vals[len(vals) - cur:]) if cur else True
            vals.append(SPACE if line_start else NARROW_SPACE); cur += 1; continue
        ch = ASCII.get(ch, ch)
        if ch in NEWGLYPH: vals.append(NEWGLYPH[ch])
        elif ch in REV: vals.append(REV[ch])
        else: raise SystemExit('character not in font: %r  (text: %s)' % (ch, t[:50]))
        cur += 1
    width = max(width, cur)
    if had_end: vals.append(END)
    return struct.pack('<%dH' % len(vals), *vals), width, lines

# ---------------------------------------------------------------- automatic word wrap
import re as _re
_TOK = _re.compile(r'\{[^}]*\}|[^ {]+| ')
def _vislen(tok):
    if tok.startswith('{'):
        return 1 if _re.fullmatch(r'\{=4(29|3\d|40)\}', tok) else 0
    return len(tok)

def wrap(text, limit=28):
    """Re-wrap every line longer than `limit` characters at spaces (tags count 0, button icons 1).
    Continuation lines of dialogue (lines starting with a space) keep their leading space."""
    out = []
    for line in text.split('\n'):
        toks = _TOK.findall(line)
        if sum(_vislen(t) for t in toks) <= limit: out.append(line); continue
        indent = ' ' if _re.match(r'^(\{[^}]*\})* ', line) else ''
        cur, n = [], 0
        for t in toks:
            w = _vislen(t)
            if t == ' ' and n + 1 > limit: continue
            if t != ' ' and n + w > limit and any(_vislen(x) for x in cur):
                while cur and cur[-1] == ' ': cur.pop()
                out.append(''.join(cur)); cur, n = ([indent] if indent else []), len(indent)
            if t == ' ' and n == len(indent) and cur and ''.join(cur).strip() == '': continue
            cur.append(t); n += w
        out.append(''.join(cur))
    return '\n'.join(out)

# ---------------------------------------------------------------- dump / build
def dump_bytes(d):
    kind, head, ents = read_meb(d); out = []
    for i, pages in enumerate(ents):
        out.append('#### %03d\n' % i)
        for k, p in enumerate(pages):
            if k: out.append('---- %d\n' % (k + 1))
            out.append(to_text(page_parts(p, kind)[1]) + '\n')
    return ''.join(out)

def parse(txt):
    blocks = {}
    for part in txt.replace('\r\n', '\n').split('#### ')[1:]:
        num, _, body = part.partition('\n'); pages = []
        for k, chunk in enumerate(body.split('\n---- ')):
            if k: chunk = chunk.partition('\n')[2]
            pages.append(chunk[:-1] if chunk.endswith('\n') else chunk)
        blocks[int(num)] = pages
    return blocks

def pad_page(p):
    """a page that is followed by another page must be a multiple of 4 bytes, or the next page
    header lands on a 2-byte boundary: PCSX2 does not care, a real PS2 freezes (address error).
    The Japanese files do the same: an invisible space goes in before the page-break code."""
    if len(p) % 4 == 0: return p
    if p[-2:] == struct.pack('<H', PAGE): return p[:-2] + struct.pack('<HH', SPACE, PAGE)
    return p + b'\0\0'

def fix_alignment(d):
    """re-pads an already built MEB (every page and entry on a 4-byte boundary)"""
    kind, head, ents = read_meb(d)
    if kind == 'small': return d
    new = [[pad_page(p) for p in e[:-1]] + [e[-1] + b'\0' * (-len(e[-1]) % 4)] for e in ents]
    if new == ents: return d
    global DEDUPE
    return write_meb(kind, head, new)

def build_bytes(d, txt):
    kind, head, ents = read_meb(d); blocks = parse(txt); new = []
    for i, pages in enumerate(ents):
        tp = blocks.get(i, [])
        if tp and len(tp) != len(pages): raise SystemExit('entry %03d: page count changed' % i)
        np = []
        for k, p in enumerate(pages):
            hdr, body, tail = page_parts(p, kind)
            if tp and tp[k] != to_text(body):
                enc, w, l = from_text(tp[k], body[-2:] == b'\xec\x06')
                if kind != 'small':
                    hdr = bytearray(hdr); hdr[0xE0] = min(w, 255); hdr[0xE1] = l; hdr = bytes(hdr)
                p = hdr + enc
                if k == len(pages) - 1: p += b'\0' * (-(len(head) + len(p)) % 4)
                else: p = pad_page(p)
            np.append(p)
        if kind != 'small' and len(np) > 1 and np != pages:      # same width for every page (the game
            mw = max(p[0xE0] for p in np) + 1                     # sizes the window from page 1)
            np = [p[:0xE0] + bytes([mw]) + p[0xE1:] for p in np]
        new.append(np)
    global DEDUPE
    if new == ents:                                   # nothing changed: keep the original bytes
        DEDUPE = False; return write_meb(kind, head, new)
    return write_meb(kind, head, new)   # no shared entries: the Japanese files never share, the game may not expect it

def main():
    a = sys.argv
    if len(a) >= 3 and a[1] == 'dump':
        dst = a[3] if len(a) > 3 else os.path.splitext(a[2])[0] + '.txt'
        open(dst, 'w', encoding='utf-8').write(dump_bytes(open(a[2], 'rb').read())); print('wrote', dst)
    elif len(a) == 5 and a[1] == 'build':
        d = open(a[2], 'rb').read(); new = build_bytes(d, open(a[3], encoding='utf-8').read())
        open(a[4], 'wb').write(new)
        sec = lambda n: -(-n // 2048)
        print('wrote %s: %d bytes (original %d) - sectors %d/%d %s' % (a[4], len(new), len(d), sec(len(new)), sec(len(d)),
              'OK' if sec(len(new)) <= sec(len(d)) else 'TOO BIG for cvm_patch'))
    elif len(a) == 4 and a[1] == 'dumpall':
        os.makedirs(a[3], exist_ok=True)
        for f in sorted(os.listdir(a[2])):
            if f.upper().endswith('.MEB'):
                open(os.path.join(a[3], f[:-4] + '.txt'), 'w', encoding='utf-8').write(dump_bytes(open(os.path.join(a[2], f), 'rb').read()))
        print('done')
    elif len(a) == 5 and a[1] == 'buildall':
        os.makedirs(a[4], exist_ok=True)
        for f in sorted(os.listdir(a[3])):
            if not f.lower().endswith('.txt'): continue
            src = os.path.join(a[2], f[:-4] + '.MEB')
            if not os.path.exists(src): print('skip (no MEB):', f); continue
            d = open(src, 'rb').read(); new = build_bytes(d, open(os.path.join(a[3], f), encoding='utf-8').read())
            if new != d:
                open(os.path.join(a[4], f[:-4] + '.MEB'), 'wb').write(new)
                big = -(-len(new) // 2048) > -(-len(d) // 2048)
                print('%-28s %7d -> %7d bytes %s' % (f[:-4] + '.MEB', len(d), len(new), 'TOO BIG' if big else ''))
    elif len(a) == 3 and a[1] == 'check':
        d = open(a[2], 'rb').read(); kind, head, ents = read_meb(d); bad = 0
        for pages in ents:
            for p in pages:
                h, body, tail = page_parts(p, kind)
                enc, w, l = from_text(to_text(body), body[-2:] == b'\xec\x06')
                if enc != body: bad += 1
        same = build_bytes(d, dump_bytes(d)) == d
        print('%s: %d entries, encoder mismatches %d, rebuild identical: %s' % (a[2], len(ents), bad, same))
    else: print(__doc__)

if __name__ == '__main__': main()
