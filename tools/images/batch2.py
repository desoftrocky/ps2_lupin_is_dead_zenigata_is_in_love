import os
WORK = os.environ.get('LUPIN_WORK', '.')   # work folder: tm2/tm2_jp (original TM2), fonts/, img/out*/ - see docs/BUILDING.md
import sys, struct, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import tim2, imgtext as T, numpy as np
from PIL import Image, ImageDraw
JP = WORK + '/tm2/tm2_jp/'; OUT = WORK + '/img/out2/'; PV = WORK + '/img/preview/'
os.makedirs(OUT, exist_ok=True)

CH = {1: 'Highway Chase: The Dragon Pursuit', 2: 'The Deadly Fist of Terror', 3: 'Inspector Zenigata Appears at Sunset',
 4: 'Operation Sleeping Beauty', 5: 'Operation Sleeping Beauty: Part 2', 6: 'The Ancient Costume', 7: 'A Dangerous Beauty?',
 8: 'Zantetsuken: One Hundred Cuts!', 9: 'Move Forward and Die, Stand Still and Die', 10: 'Give It a Grand Finale!',
 11: 'A Delicate Flower Blooming Downtown', 12: "A Sign of Love: The Azure Sea Crab's Jinx", 13: 'The Zenigata Casebook: Cornering Lupin',
 14: 'Gunshots Foretell Fate', 15: 'A Love That Cannot Be Fulfilled', 16: 'Two Ancient Documents', 17: 'Strike First: Steal the Black Crystal',
 18: 'A British Hotel in China', 19: 'A Three-Way Brawl', 20: 'The Ancient Costume in All Its Splendor', 21: 'A Dangerous Beauty!',
 22: 'Jigen the Desperado', 23: 'The Ultimate Weapon: Arsene Koichi', 24: 'Will There Be No Happy Ending?', 25: 'Track Down the Stalker',
 26: 'A Close Call in Chinatown!', 27: 'A Suite For Just the Two Of Us', 28: 'Flower of Doubt', 29: 'Scent of Love Vanishes With the Sea Breeze',
 30: 'Blossoms Falling Into the Dawn Sky'}
RED = dict(fill=(255, 238, 175), rings=((1, (209, 24, 10)), (3, (145, 13, 24))))

def split2(t):
    w = t.split(); best = None
    for i in range(1, len(w)):
        a, b = ' '.join(w[:i]), ' '.join(w[i:]); s = max(len(a), len(b))
        if best is None or s < best[0]: best = (s, a, b)
    return [best[1], best[2]] if best else [t]

# ---------------- 35CHAPTER_51/52 : 184x64 cells, col-major, 8 rows
def chapter_cells():
    for tex, chs in (('35CHAPTER_51', range(1, 17)), ('35CHAPTER_52', list(range(17, 31)) + ['EXTRA'])):
        orig = tim2.to_image(tim2.read(JP + tex + '.TM2')[1][0])
        img = Image.new('RGBA', (512, 512), (0, 0, 0, 0))
        for k, ch in enumerate(chs):
            x0, y0 = (k // 8) * 184, (k % 8) * 64
            text = 'Bonus Gallery' if ch == 'EXTRA' else CH[ch]
            lines = [text] if len(text) <= 16 else split2(text)
            size = 24
            while size > 14 and max(T.font('cond7', size).getlength(l) for l in lines) > 170: size -= 1
            f = T.font('cond7', size)
            m = Image.new('L', (184, 64), 0); d = ImageDraw.Draw(m)
            lh = size + 2; top = 32 - lh * len(lines) / 2 + lh / 2
            for i, l in enumerate(lines): d.text((92, top + i * lh), l, font=f, fill=255, anchor='mm')
            img.alpha_composite(T.outlined(m, **RED), (x0, y0))
        # keep anything outside the used cells (none in JP except the cells)
        tim2.encode_with_palette(JP + tex + '.TM2', img, OUT + tex + '.TM2')

# ---------------- 45MEMORY_04 (save screen titles) + ELF records
REC0 = 0x599720          # file offset in SLPS_257.40: records of 9 floats (x, y, u0, v0, u1, v1, w, h, 0)
PIECES = {}              # chapter -> list of record indices
r = 0
for ch in range(1, 31):
    n = 2 if ch in (5, 21, 30) else 1
    PIECES[ch] = list(range(r, r + n)); r += n
assert r == 33
def save_titles(elf_in, elf_out):
    img = Image.new('RGBA', (512, 512), (0, 0, 0, 0))
    elf = bytearray(open(elf_in, 'rb').read())
    for k in range(33):
        v = struct.unpack_from('<9f', elf, REC0 + k * 36); assert v[6] == v[4] - v[2] + 1 and v[7] == 32, (k, v)
    maxw = 352
    for size0 in (21, 20, 19, 18):
        items = []
        for ch in range(1, 31):
            t = '\u201c' + CH[ch] + '\u201d'; size = size0
            while T.font('cond7', size).getlength(t) + 10 > maxw and size > 13: size -= 1
            items.append((ch, t, size, int(T.font('cond7', size).getlength(t)) + 10))
        rows = [[0] for _ in range(16)]; rows[15][0] = 8        # last 8 px of the last row: empty slot
        place = {}; ok = True
        for ch, t, size, w in sorted(items, key=lambda it: -it[3]):
            for ri, rw in enumerate(rows):
                if rw[0] + w <= 512: place[ch] = (rw[0], ri * 32); rw[0] += w; break
            else: ok = False; break
        if ok: break
    assert ok
    for ch, t, size, w in items:
        x, y = place[ch]; f = T.font('cond7', size)
        m = Image.new('L', (w, 32), 0); ImageDraw.Draw(m).text((5, 16), t, font=f, fill=255, anchor='lm')
        img.alpha_composite(T.outlined(m, fill=(253, 226, 174), rings=((1, (145, 28, 34)), (2, (130, 0, 13)))), (x, y))
        recs = PIECES[ch]
        struct.pack_into('<9f', elf, REC0 + recs[0] * 36, 40.0, 108.0, x, y, x + w - 1, y + 31, w, 32, 0)
        if len(recs) == 2:   # second piece -> empty 8 px slot (x 0-7 of the last row)
            struct.pack_into('<9f', elf, REC0 + recs[1] * 36, 40.0 + w, 108.0, 0, 480, 7, 511, 8, 32, 0)
    print('save titles font', size0)
    open(elf_out, 'wb').write(elf)
    tim2.encode_with_palette(JP + '45MEMORY_04.TM2', img, OUT + '45MEMORY_04.TM2')
    return img

# ---------------- 45MEMORY_06 scenario names (green, left x=26)
def scenario_names():
    names = ["Lupin: 'Three Days to Live'", "Zenigata: 'Forbidden Love'", "Lupin: 'Treasure of Truth'", "Zenigata: 'True Love'"]
    img = Image.new('RGBA', (256, 128), (0, 0, 0, 0))
    for i, n in enumerate(names):
        f = T.fit_font(n, 'cond', 21, 222)
        m = Image.new('L', (256, 32), 0); ImageDraw.Draw(m).text((26, 17), n, font=f, fill=255, anchor='lm')
        img.alpha_composite(T.outlined(m, fill=(109, 220, 122), rings=((1, (29, 75, 38)), (2, (17, 52, 25)))), (0, i * 32))
    tim2.encode_with_palette(JP + '45MEMORY_06.TM2', img, OUT + '45MEMORY_06.TM2')

# ---------------- 45MEMORY_03: replace the katakana "ファイル" (2x) and "総プレイ時間"
def memory03():
    src = tim2.to_image(tim2.read(JP + '45MEMORY_03.TM2')[1][0]); img = src.copy()
    pal = tim2.palette(tim2.read(JP + '45MEMORY_03.TM2')[1][0])
    a = np.array(src)
    def colours(x0, x1, y0, y1):     # most common fill / outline colours of that label
        from collections import Counter
        c = Counter(tuple(p) for p in a[y0:y1, x0:x1].reshape(-1, 4) if p[3] == 255)
        cs = sorted(c, key=lambda p: -sum(int(q) for q in p[:3]))
        return cs[0][:3], cs[-1][:3]
    def put(text, x0, x1, y0, y1, size, cfrom=None):
        fill, dark = colours(*(cfrom or (x0, x1, y0, y1)))
        arr = np.array(img); arr[y0:y1, x0:x1] = 0; im2 = Image.fromarray(arr)
        f = T.fit_font(text, 'cond7', size, x1 - x0 - 4)
        m = Image.new('L', (x1 - x0, y1 - y0), 0); ImageDraw.Draw(m).text((x1 - x0 - 2, (y1 - y0) // 2 + 1), text, font=f, fill=255, anchor='rm')
        im2.alpha_composite(T.outlined(m, fill=fill, rings=((2, dark),)), (x0, y0)); return im2
    img = put('FILE', 1, 70, 78, 104, 22)
    img = put('FILE', 137, 206, 78, 104, 22)
    img = put('PLAY TIME', 151, 234, 104, 128, 18, cfrom=(1, 70, 78, 104))
    tim2.encode_with_palette(JP + '45MEMORY_03.TM2', img, OUT + '45MEMORY_03.TM2')

# ---------------- button hints
def buttons():
    # 02B: black boxes with (O) icon at x 0..23, rows of 24 px; widths 96/120/96
    p = tim2.read(JP + '45OPTION_02B.TM2')[1][0]; src = np.array(tim2.to_image(p))
    rows = [('Confirm', 96), ('Use Item', 120), ('Settings', 96)]
    for i, (t, w) in enumerate(rows):
        src[i*24:i*24+24, 24:w] = (0, 0, 0, 255)
    img = Image.fromarray(src)
    for i, (t, w) in enumerate(rows):
        f = T.fit_font(t, 'cond', 18, w - 28)
        ImageDraw.Draw(img).text((26, i * 24 + 12), t, font=f, fill=(254, 254, 254, 255), anchor='lm')
    tim2.encode_with_palette(JP + '45OPTION_02B.TM2', img, OUT + '45OPTION_02B.TM2')
    # 02C: transparent, (X) icons at 5..20 and 133..148
    p = tim2.read(JP + '45OPTION_02C.TM2')[1][0]; src = np.array(tim2.to_image(p))
    labels = [('Back to Game', 23, 108, 0), ('Back to Title', 151, 250, 0), ('Back to Top', 23, 108, 24), ('Cancel', 151, 224, 24)]
    for t, x0, x1, y0 in labels: src[y0:y0+24, x0:x1] = 0
    img = Image.fromarray(src)
    sz = min(T.fit_font(t, 'cond', 18, x1 - x0 - 4).size for t, x0, x1, y0 in labels)
    for t, x0, x1, y0 in labels:
        f = T.font('cond', sz)
        m = Image.new('L', (x1 - x0, 24), 0); ImageDraw.Draw(m).text((2, 12), t, font=f, fill=255, anchor='lm')
        img.alpha_composite(T.outlined(m, fill=(243, 243, 243), rings=((1, (34, 34, 34)), (2, (0, 0, 0)))), (x0, y0))
    tim2.encode_with_palette(JP + '45OPTION_02C.TM2', img, OUT + '45OPTION_02C.TM2')

# ---------------- memory card messages (45ME_FONT00/01.BIN): one line per 24 px row, centred
PS = 'memory card (8MB)(for PlayStation\u00ae2)'
MSG = {
 ('45ME_FONT00', 0): ['In MEMORY CARD slot 1,', 'now accessing the ' + PS + '.', 'Do not switch off or reset the PlayStation\u00ae2 console,',
   'and do not insert or remove the memory card (8MB)', '(for PlayStation\u00ae2) while this is in progress.', 'The ' + PS + ' is not',
   'inserted correctly in MEMORY CARD slot 1.', 'At least 160KB of free space is required to save this game.',
   'If you continue, you will not be able to', 'save your game data. Is that OK?', 'the ' + PS, 'may be damaged.',
   'There is not enough free space.', 'from the ' + PS + ',', 'now loading game data.', 'Game data loaded.',
   'Failed to load game data.', 'Retry?', 'The game data may be damaged.', 'Stop loading the system data?'],
 ('45ME_FONT00', 1): ['is not formatted.', 'the ' + PS, 'contains no data for this game.', 'Please select a file.',
   "Please select a file to save this game's data to.", 'Is this file OK?', 'The selected file already contains data for this game.',
   "If you overwrite this file with this game's data,", 'the previous data will be lost. Is that OK?', 'on the ' + PS + ',',
   'create data for this game?', 'Creating system data for this game...', 'Saving game data...', 'Game data created.',
   'on the ' + PS + ',', 'creating game data failed.', 'You will not be able to save your game data.', 'Format it?',
   'the ' + PS, 'is being formatted...'],
 ('45ME_FONT01', 0): ['Formatting complete.', 'Formatting failed.', 'If you start the game as it is,',
   'you will not be able to save your game data.', 'Is that OK?', 'Save your progress so far?', 'Game data overwritten.',
   'Failed to overwrite game data.', 'Cancel saving?', 'has been swapped.', "Choose a file to save this game's data to?",
   'Save the changed game settings', 'to the system data?', 'Saving system data...', 'System data overwritten.',
   'Failed to overwrite system data.', 'Cancel saving system data?', 'has been swapped.', 'Overwrite the system data?',
   'Game data saved.', 'Failed to save game data.'],
}
MSG[('45ME_FONT01', 1)] = MSG[('45ME_FONT01', 0)]
L0 = [0,1,2,3,0,0,0,1,1,1,2,2,2,3,3,3]; L1 = [0,1,2,3,1,2,3,0,2,3,0,1,3,0,1,2]
ENC = {(L0[v], L1[v]): v for v in range(16)}
def render_page(lines):
    f = T.font('cond', 19)
    lv = np.zeros((512, 512), np.uint8)
    for i, t in enumerate(lines):
        ff = T.fit_font(t, 'cond', 19, 496)
        m = Image.new('L', (512, 24), 0); ImageDraw.Draw(m).text((256, 13), t, font=ff, fill=255, anchor='mm')
        core = np.array(m)
        d1 = np.array(T.dilate(m, 1)); d2 = np.array(T.dilate(m, 2))
        row = np.zeros((24, 512), np.uint8)
        row[d2 > 60] = 1; row[d1 > 60] = 2; row[core > 110] = 3
        lv[i*24:(i+1)*24] = row
    return lv
def me_fonts():
    pages = {}
    for f in ('45ME_FONT00', '45ME_FONT01'):
        raw = bytearray(open(JP + f + '.BIN', 'rb').read())
        p0, p1 = render_page(MSG[(f, 0)]), render_page(MSG[(f, 1)])
        enc = np.vectorize(lambda a, b: ENC[(a, b)])(p0.ravel(), p1.ravel()).astype(np.uint8)
        raw[:131072] = (enc[0::2] | (enc[1::2] << 4)).tobytes()
        open(OUT + f + '.BIN', 'wb').write(raw); pages[f] = (p0, p1)
    return pages

if __name__ == '__main__':
    chapter_cells(); scenario_names(); memory03(); buttons()
    save_titles(WORK + '/dist5/patch/SLPS_257.40', OUT + 'SLPS_257.40')
    pg = me_fonts()
    # previews
    sh = Image.new('RGB', (1024, 1024), (30, 30, 45))
    for i, n in enumerate(['35CHAPTER_51', '35CHAPTER_52']):
        im = tim2.to_image(tim2.read(OUT + n + '.TM2')[1][0]); sh.paste(im, (i * 512, 0), im)
    im = tim2.to_image(tim2.read(OUT + '45MEMORY_04.TM2')[1][0]); sh.paste(im, (0, 512), im)
    y = 512
    for n in ['45MEMORY_06', '45MEMORY_03', '45OPTION_02B', '45OPTION_02C']:
        im = tim2.to_image(tim2.read(OUT + n + '.TM2')[1][0]); sh.paste(im, (520, y), im); y += im.height + 8
    sh.save(PV + 'batch2_preview.png')
    me = Image.new('L', (1024, 1024))
    for i, (f, k) in enumerate([('45ME_FONT00', 0), ('45ME_FONT00', 1), ('45ME_FONT01', 0)]):
        me.paste(Image.fromarray((pg[f][k] * 85).astype(np.uint8)), ((i % 2) * 512, (i // 2) * 512))
    me.save(PV + 'memorycard_preview.png')
    print('ok')
