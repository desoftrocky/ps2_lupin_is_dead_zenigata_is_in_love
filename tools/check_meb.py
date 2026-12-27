#!/usr/bin/env python3
"""Checks translated MEB files against the rules a REAL PS2 needs (PCSX2 is more forgiving).

  python check_meb.py FOLDER_ORIGINAL_JP_MEB FOLDER_TRANSLATED_MEB

Every rule below was found by testing on real hardware (OPL, USB):
  1. file size and every entry/page offset must be a multiple of 4 bytes
     (a page that ends on a 2-byte boundary freezes the console)
  2. a text box may not have more lines than the Japanese file uses for the same kind of text
     (dialogue: name + 2 lines; a 4th line makes the game scroll and freeze)
  3. no line longer than the window allows (lupin_rules.cap_for)
  4. the file should not grow much: the copies inside the .CNT area packs are loaded together
     with the movie buffers, and an area pack that grows too much freezes movie playback
"""
import os, re, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lupin_text as T
from lupin_rules import cap_for

def kind(t):
    return 'choice' if '{6EF}' in t else ('name' if t.startswith('{C:') else 'plain')

def visible(line):
    return len(re.sub(r'\{[^}]*\}', '', line))

def check(orig_dir, new_dir):
    problems = 0
    for fn in sorted(os.listdir(new_dir)):
        if not fn.upper().endswith('.MEB'): continue
        new = open(os.path.join(new_dir, fn), 'rb').read()
        op = os.path.join(orig_dir, fn)
        if not os.path.exists(op): print('  ? %s: no Japanese original to compare' % fn); continue
        old = open(op, 'rb').read()
        if new[:7] == b'NEXTECH':
            n = struct.unpack_from('<I', new, 0x14)[0]
            offs = [struct.unpack_from('<I', new, 0x18 + 4 * i)[0] for i in range(n)]
            if len(new) % 4 or any(o % 4 for o in offs):
                print('  X %s: not 4-byte aligned' % fn); problems += 1
        k, h, ents = T.read_meb(new); ko, ho, eo = T.read_meb(old)
        limit = {}
        for e in eo:
            for p in e:
                t = T.to_text(T.page_parts(p, ko)[1]); limit[kind(t)] = max(limit.get(kind(t), 1), t.count('\n') + 1)
        if 'MES' in fn: limit['name'] = max(limit.get('name', 1), 3); limit['choice'] = max(limit.get('choice', 1), 6)
        cap = cap_for(fn)
        for i, e in enumerate(ents):
            for j, p in enumerate(e):
                t = T.to_text(T.page_parts(p, k)[1]); lines = t.split('\n')
                if len(lines) > limit.get(kind(t), 1):
                    print('  X %s #%d: %d lines (Japanese max %d): %r' % (fn, i, len(lines), limit.get(kind(t), 1), t[:70])); problems += 1
                for ln in lines:
                    if not ln.startswith('{6E') and visible(ln) > cap:
                        print('  X %s #%d: line of %d characters (max %d): %r' % (fn, i, visible(ln), cap, ln[:60])); problems += 1
        if len(new) > len(old) * 1.15:
            print('  ! %s: %d bytes, %d%% larger than the Japanese file' % (fn, len(new), (len(new) - len(old)) * 100 // len(old)))
    print('%d problem(s)' % problems)
    return problems

if __name__ == '__main__':
    if len(sys.argv) != 3: print(__doc__); sys.exit(1)
    sys.exit(1 if check(sys.argv[1], sys.argv[2]) else 0)
