import os
WORK = os.environ.get('LUPIN_WORK', '.')   # work folder: tm2/tm2_jp (original TM2), fonts/, img/out*/ - see docs/BUILDING.md
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import tim2, imgtext as T
from PIL import Image
import numpy as np
JP = WORK + '/tm2/tm2_jp/'; OUT = WORK + '/img/out/'; PV = WORK + '/img/preview/'

M = {  # mission objective
 'korin_chase': 'Chase Korin',
 'tenryu_info': 'Get information on the Tenryukai',
 'crystal': 'Find the Black Crystal',
 'sneak_in': 'Get in without using the front entrance',
 'ginrei_find': 'Find out where Ginrei is and get close',
 'wig': "Hook the manager's wig",
 'ginrei_room': "Sneak into Ginrei's room",
 'costume': "Find Fujiko's costume",
 'path': 'Clear a path to the treasure',
 'korin_beat': 'Defeat Korin',
 'hold_off': 'Hold off the pursuers',
 'bond': 'Deepen your bond with Ginrei',
 'lupin_chase': 'Chase Lupin',
 'man_chase': 'Chase the mysterious man',
 'thugs': 'Beat up the thugs',
 'korin_car': "Catch up to Korin's car",
 'evade': 'Get past the enemy cars',
 'remove': 'Take out the enemy cars in your way',
 'contest': 'Win the contest',
 'wipe_out': 'Wipe out all the pursuers',
}
A = {
 'airport': 'Aokai Airport', 'downtown': 'Downtown', 'hideout': 'Tenryukai Hideout',
 'manfu': 'Manfukyo', 'h_ent': 'Aokai Hotel - Entrance', 'h_out': 'Aokai Hotel - Exterior',
 'contest': 'Miko Contest Venue', 'lab': 'Underground Labyrinth', 'lab_deep': 'Underground Labyrinth - Depths',
 'h_hall': 'Aokai Hotel - Corridor', 'shop': 'Downtown - Shopping Street', None: None,
}
FILES = {
 '00MAP_FONT_01': ('korin_chase', 'airport'), '01MAP_FONT_02': ('tenryu_info', 'downtown'),
 '02MAP_FONT_17': ('crystal', 'hideout'), '03MAP_FONT_03': ('sneak_in', 'manfu'),
 '04MAP_FONT_04': ('ginrei_find', 'h_ent'), '04MAP_FONT_04B': ('wig', 'h_ent'),
 '05MAP_FONT_05': ('ginrei_room', 'h_out'), '06MAP_FONT_06': ('costume', 'contest'),
 '07MAP_FONT_09': ('path', 'lab'), '08MAP_FONT_10': ('korin_beat', 'lab_deep'),
 '09MAP_FONT_08': ('hold_off', None), '10MAP_FONT_16': ('sneak_in', 'manfu'),
 '11MAP_FONT_04B': ('wig', 'h_ent'), '11MAP_FONT_18': ('ginrei_find', 'h_ent'),
 '12MAP_FONT_19': ('ginrei_room', 'h_out'), '13MAP_FONT_20': ('costume', 'contest'),
 '14MAP_FONT_23': ('korin_chase', 'lab'), '15MAP_FONT_24': ('korin_beat', 'lab_deep'),
 '16MAP_FONT_24': ('korin_beat', 'lab_deep'), '17MAP_FONT_12': ('bond', None),
 '18MAP_FONT_13': ('lupin_chase', 'h_hall'), '19MAP_FONT_14': ('korin_chase', 'lab'),
 '20MAP_FONT_26': ('man_chase', 'shop'), '21MAP_FONT_15': ('korin_beat', 'lab_deep'),
 '22MAP_FONT_11': ('thugs', 'downtown'), '23MAP_FONT_25': ('thugs', 'downtown'),
 '24MAP_FONT_27': ('bond', None), '25MAP_FONT_28': ('lupin_chase', 'h_hall'),
 '26MAP_FONT_29': ('korin_chase', 'lab'), '27MAP_FONT_30': ('korin_beat', 'lab_deep'),
 '28MAP_FONT_30': ('korin_beat', 'lab_deep'), '29MAP_FONT_01B': ('korin_car', None),
 '29MAP_FONT_01D': ('evade', None), '29MAP_FONT_01E': ('remove', None),
 '30MAP_FONT_21': ('contest', None), '31MAP_FONT_22': ('wipe_out', None),
}

# missions that the game shows with the LEFT HALF ONLY (Japanese texture has nothing in the right half)
HALF = set()
for _n in FILES:
    _a = np.array(tim2.to_image(tim2.read(JP + _n + '.TM2')[1][0]))[72:128, :, 3]
    if _a.max() <= 40: HALF.add(_n)
SHORT = {'remove': 'Take out the enemy cars', 'path': 'Clear a path to the treasure', 'bond': 'Deepen your bond with Ginrei'}

def render_half(mission, area):
    img = Image.new('RGBA', (256, 128), (0, 0, 0, 0))
    f = T.fit_font(mission, 'cond', 30, 244, minsize=18)
    m = T.text_mask(mission, f, (256, 48), (128, 25), anchor='mm')
    img.alpha_composite(T.outlined(m, fill=(243, 243, 243), rings=((2, (10, 108, 4)), (3, (12, 64, 7)))), (0, 0))
    if area:
        fa = T.fit_font(area, 'cond', 22, 240)
        ma = T.text_mask(area, fa, (256, 24), (8, 12), anchor='lm')
        img.alpha_composite(T.outlined(ma, fill=(241, 241, 241), rings=((1, (8, 8, 8)),)), (0, 48))
    return img

def render(mission, area):
    img = Image.new('RGBA', (256, 128), (0, 0, 0, 0))
    # neon strip 512x48, text baseline so glyphs occupy rows ~10..38
    f = T.fit_font(mission, 'cond', 30, 490)
    m = T.text_mask(mission, f, (512, 48), (256, 25), anchor='mm')
    strip = T.outlined(m, fill=(243, 243, 243), rings=((2, (10, 108, 4)), (3, (12, 64, 7))))
    img.alpha_composite(strip.crop((0, 0, 256, 48)), (0, 0))
    img.alpha_composite(strip.crop((256, 0, 512, 48)), (0, 72))
    if area:
        fa = T.fit_font(area, 'cond', 22, 240)
        ma = T.text_mask(area, fa, (256, 24), (8, 12), anchor='lm')
        img.alpha_composite(T.outlined(ma, fill=(241, 241, 241), rings=((1, (8, 8, 8)),)), (0, 48))
    return img

def preview(img):
    """how the game shows it: strip L+R joined, area name below"""
    bg = Image.new('RGBA', (512, 80), (60, 60, 90, 255))
    if img.crop((0, 72, 256, 120)).getextrema()[3][1] <= 40:     # half-width mission: shown centred
        bg.alpha_composite(img.crop((0, 0, 256, 48)), (128, 0))
    else:
        bg.alpha_composite(img.crop((0, 0, 256, 48)), (0, 0)); bg.alpha_composite(img.crop((0, 72, 256, 120)), (256, 0))
    bg.alpha_composite(img.crop((0, 48, 256, 72)), (0, 52)); return bg

if __name__ == '__main__':
    pv = []
    for n, (mk, ak) in FILES.items():
        img = render_half(SHORT.get(mk, M[mk]), A[ak]) if n in HALF else render(M[mk], A[ak])
        tim2.encode_with_palette(JP + n + '.TM2', img, OUT + n + '.TM2')
        d, p = tim2.read(OUT + n + '.TM2'); back = tim2.to_image(p[0])
        pv.append((n, preview(back)))
    sheet = Image.new('RGBA', (512, 84 * len(pv)), (30, 30, 30, 255))
    for i, (n, im) in enumerate(pv): sheet.alpha_composite(im, (0, i * 84))
    sheet.convert('RGB').save(PV + 'MAP_FONT_preview.png')
    print(len(pv), 'done; half-width:', len(HALF))
