"""Line-length rules per MEB file (characters per line after the Italian-style ELF patch)."""
import re
DIALOG = 40
# hard limit of the game window (characters per line, after the ELF patch = 2x the Japanese limit);
# a longer line is cut by the game in the middle of a word, so we always wrap below it
CAP = {'UNITNAME': 26, 'CHAPTER': 28, '29INFO_SCROLL': 52, '29INFO_': 10, '29LOAD': 12, '35OMAKEMOVIE': 62,
       '44ITEMHELP': 28, '44ITEM': 24, '44MEMO': 16, '44OPTION': 40, '45OPTION': 40, '44RESULT': 24,
       '44SKILLCOMMAND': 24, '45CAPTION': 18, '45EXTERIOR': 18, '45SAVELOAD': 14, '45TUTORIAL': 59,
       '35CHAPTERHELP': 40}
def cap_for(fn):
    if re.search(r'AREA\d+MES|MINI0+MES|DOOREVENT', fn): return 45
    for k in sorted(CAP, key=len, reverse=True):
        if k in fn: return CAP[k]
    return 40

def is_dialog(fn): return bool(re.search(r'AREA\d+MES|MINI0+MES|DOOREVENT', fn))

def limit_for(fn, jp_body):
    """returns (wrap_limit, max_lines or None); never above the window's hard limit"""
    cap = cap_for(fn)
    w, l = _limit(fn, jp_body)
    return min(w or cap, cap), l

def _limit(fn, jp_body):
    centered = jp_body.lstrip().startswith('{6E8}')
    if centered: return 44, None
    if is_dialog(fn): return DIALOG, None
    if fn == '45TUTORIAL': return 40, 4
    if re.search(r'CHAPTER\d+$', fn): return 26, 4
    if fn == '35CHAPTERHELP': return 26, 3
    if fn == '44ITEMHELP': return 24, 3
    if fn == '44MEMO': return 16, 3
    if fn == '44SKILLCOMMAND': return 21, 3
    if fn in ('45OPTION', '44OPTION'): return 24, 3
    return None, None                                   # names, titles, captions: never wrapped

# pixel width (Italian width tables): units per character; measured screen space for dialogue ~ 440 units
_IT_ADV = None
def units(text):
    global _IT_ADV
    if _IT_ADV is None:
        import os
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'it_widths.bin')
        _IT_ADV = open(p, 'rb').read() if os.path.exists(p) else b''
    t = re.sub(r'\{=4(29|3\d|40)\}', '@', text); t = re.sub(r'\{[^}]*\}', '', t)
    n = 0
    for c in t:
        k = ord(c) - 0x20
        if c == ' ': n += 6
        elif c == '@': n += 22
        elif _IT_ADV and 0 <= k < 95: n += _IT_ADV[k]
        else: n += 12
    return n
