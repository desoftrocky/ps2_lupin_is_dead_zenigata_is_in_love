import os
WORK = os.environ.get('LUPIN_WORK', '.')   # work folder: tm2/tm2_jp (original TM2), fonts/, img/out*/ - see docs/BUILDING.md
import sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import tim2, imgtext as T
from PIL import Image, ImageDraw
JP = WORK + '/tm2/tm2_jp/'; OUT = WORK + '/img/out/'; PV = WORK + '/img/preview/'
T.FONTS['fred'] = WORK + '/fonts/fredoka-latin-500-normal.ttf'
TITLES = {  # file index -> (chapter, short English title, max 20 letters without spaces)
 0: (1, 'Highway Dragon Chase'), 1: (2, 'Deadly Fist of Terror'), 2: (17, 'Steal the Black Crystal'),
 3: (3, 'Zenigata at Sunset'), 4: (4, 'Sleeping Beauty Plan'), 5: (5, 'Sleeping Beauty Plan 2'),
 6: (6, 'The Ancient Costume'), 7: (9, 'Go and Die, Stop and Die'), 8: (10, 'Give It a Grand Finale!'),
 9: (8, 'Zantetsuken: 100 Cuts!'), 10: (16, 'Two Ancient Documents'), 11: (18, 'A British Hotel in China'),
 12: (19, 'A Three-Way Brawl'), 13: (20, 'A Splendid Costume'), 14: (23, 'Ultimate Weapon Koichi'),
 15: (24, 'No Happy Ending?'), 16: (24, 'No Happy Ending?'), 17: (12, 'Love and the Crab Jinx'),
 18: (13, 'Zenigata Corners Lupin'), 19: (14, 'Gunshots Foretell Fate'), 20: (26, 'Chinatown Close Call!'),
 21: (15, 'A Love Not Meant to Be'), 22: (11, 'A Flower Downtown'), 23: (25, 'Track Down the Stalker'),
 24: (27, 'A Suite for Two'), 25: (28, 'Flower of Doubt'), 26: (29, 'Love Fades on the Breeze'),
 27: (30, 'Blossoms in the Dawn Sky'), 28: (30, 'Blossoms in the Dawn Sky'), 29: (1, 'Highway Dragon Chase'),
 31: (22, 'Jigen the Desperado'),
}
FILL = (229, 229, 229)

def split2(t):
    w = t.split(); best = None
    for i in range(1, len(w)):
        a, b = ' '.join(w[:i]), ' '.join(w[i:]); s = max(len(a), len(b))
        if best is None or s < best[0]: best = (s, a, b)
    return [best[1], best[2]] if best else [t]

def card(title):
    img = Image.new('RGBA', (512, 512), (0, 0, 0, 255)); d = ImageDraw.Draw(img)
    lines = split2(title)
    size = 64
    while max(T.font('fred', size).getlength(l) for l in lines) > 400: size -= 2
    f = T.font('fred', size)
    for i, l in enumerate(lines):
        d.text((256, 168 + i * 100), l, font=f, fill=FILL + (255,), anchor='mm')
    return img

import json
JPCOUNT = {i: v[1] for i, v in enumerate(json.load(open(WORK + '/img/capcount.json'))['tm2_jp']) if v != -1}
FLASH_OVERRIDE = {25: 'Flow', 7: 'Stop and Die', 21: 'Love'}
def flash_text(i, title):
    """letters that the game flashes one by one: it shows exactly JPCOUNT[i] cells.
    Pick the contiguous run of whole words with the most letters that fits."""
    if i in FLASH_OVERRIDE: return FLASH_OVERRIDE[i]
    n = JPCOUNT[i]; w = title.split(); best = ('', 0)
    for a in range(len(w)):
        for b in range(a + 1, len(w) + 1):
            k = sum(len(x) for x in w[a:b])
            stop = {'the', 'a', 'an', 'of', 'in', 'on', 'and', 'to', 'for', 'it', 'go'}
            bad = w[a].lower().strip(',!?:') in stop or w[b-1].lower().strip(',!?:') in stop
            if a > 0 and w[a][0].islower() and w[a][0] not in '0123456789': bad = bad or False
            if k <= n and not bad and k > best[1]: best = (' '.join(w[a:b]), k)
    return best[0] if best[1] >= 3 else title.replace(' ', '')[:n]

def grid(title):
    letters = [c for c in title if c != ' ']
    assert len(letters) <= 20, title
    img = Image.new('RGBA', (512, 512), (0, 0, 0, 255)); d = ImageDraw.Draw(img)
    f = T.font('fred', 112)
    for i, c in enumerate(letters):
        x = 48 + (i % 5) * 96; y = (i // 5) * 128
        d.text((x, y + 64), c, font=f, fill=FILL + (255,), anchor='mm')
    return img

if __name__ == '__main__':
    sheet = Image.new('RGB', (1024, 256 * len(TITLES)))
    for k, (i, (ch, t)) in enumerate(sorted(TITLES.items())):
        n = f'{i:02d}'
        c, g = card(t), grid(flash_text(i, t))
        tim2.encode_with_palette(JP + n + 'CAPTION00.TM2', c, OUT + n + 'CAPTION00.TM2')
        tim2.encode_with_palette(JP + n + 'CAPTION01.TM2', g, OUT + n + 'CAPTION01.TM2')
        for j, nm in enumerate(['CAPTION00', 'CAPTION01']):
            im = tim2.to_image(tim2.read(OUT + n + nm + '.TM2')[1][0]).convert('RGB')
            sheet.paste(im.resize((256, 256)), (j * 256, k * 256))
        ImageDraw.Draw(sheet).text((520, k * 256 + 10), f'{n}  Chapter {ch}\n{t}\nflash: {flash_text(i, t)} (JP {JPCOUNT[i]})', fill=(255, 255, 0))
    sheet.save(PV + 'CAPTION_preview.jpg', quality=85); print('ok')
